"""Regles de l'horari (XML de FET): què en veu cada pantalla, com es puja un
XML nou i com es gestionen les seves versions.

Les funcions de lectura reben el `Dia` (l'horari vigent a la data de treball);
sense XML, responen buit amb `xml_missing`."""

import hashlib
import logging
import os
import shutil
import uuid
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path
from typing import BinaryIO, cast

import defusedxml.ElementTree as SafeET  # type: ignore[import-untyped]
from defusedxml import DefusedXmlException  # type: ignore[import-untyped]
from sqlalchemy.orm import Session

import rellotge
from absencia_coberta.services import absencies_cobertes_del_dia, de_fora_de_l_horari
from configuracio.repositories import ConfiguracioRepository
from database import get_data_db_session, get_data_dir_for_institucio
from errors_domini import MissingXmlError, NoTrobat, NoValid
from horari.context import invalidar_horari
from horari.domain import Dia
from horari.lector import GestorHorariWeb
from horari.repositories import XMLVersionRepository
from horari.sincronitzacio import sincronitza_professors
from i18n_setup import translate as _
from models import XMLVersion
from substitucions.domain import DiaEscolar, substituts_no_valids
from substitucions.repositories import SubstitucioRepository
from textos import nom_net
from vigilancies.analisi import analitza_vigilancies
from vigilancies.repositories import VigilanciaRepository

log = logging.getLogger(__name__)


# ---------------------------------------------------------------- lectura


def estat(dia: Dia) -> dict:
    """Si hi ha horari i quants professors i hores té."""
    try:
        horari = dia.horari
    except MissingXmlError:
        return {
            "data_actual": rellotge.ara().date(),
            "horari_carregat": False,
            "num_professors": 0,
            "num_hores": 0,
            "xml_missing": True,
        }
    return {
        "data_actual": rellotge.ara().date(),
        "horari_carregat": True,
        "num_professors": len(horari.professors),
        "num_hores": len(horari.hores),
    }


def professors(dia: Dia) -> dict:
    """Els professors, fins a l'últim configurat, per ordre alfabètic."""
    try:
        horari = dia.horari
    except MissingXmlError:
        return {"professors": [], "xml_missing": True}
    # horari.professors ja té el límit aplicat (veure core/horari.py línia 50-62)
    return {"professors": sorted(horari.professors)}


def hores(dia: Dia) -> dict:
    """Les hores del dia en l'ordre de l'XML (no alfabètic)."""
    try:
        horari = dia.horari
    except MissingXmlError:
        return {"hores": [], "xml_missing": True}
    return {
        "hores": horari.hores  # Ja estan en l'ordre correcte de l'XML
    }


def tots_els_professors(dia: Dia) -> dict:
    """TOTS els professors de l'XML, sense el límit de l'últim professor."""
    try:
        horari = dia.horari

        # Llegir professors directament del XML sense límit
        tree = ET.parse(horari.xml_path)
        root = tree.getroot()

        # En ORDRE del document XML (és l'ordre que fa servir el límit
        # ultim_professor_subs a horari.lector.py), amb el nom cru (amb els espais
        # inicials, que a FET distingeixen secundària de primària) i el net.
        professors_ordenats = []
        for teacher in root.findall("Teacher"):
            nom_cru = teacher.get("name", "")
            nom = nom_net(nom_cru)
            if nom:
                professors_ordenats.append({"nom": nom, "nom_cru": nom_cru})

        # Llista plana ordenada alfabèticament (compatibilitat: professors de baixa)
        professors = sorted(p["nom"] for p in professors_ordenats)

        return {"professors": professors, "professors_ordenats": professors_ordenats, "total": len(professors)}
    except MissingXmlError:
        return {"professors": [], "total": 0, "xml_missing": True}


def professors_del_dia(dia: Dia, *, inclou_absencies: bool) -> dict:
    """Els professors amb el límit de l'últim professor i, si es demanen, a part
    els que hi tenen una absència coberta (amb la data de fi)."""
    try:
        horari = dia.horari

        resposta = {"professors": horari.professors, "total": len(horari.professors)}
        if inclou_absencies:
            # Els que tenen una absència coberta aquell dia: ja no són a la llista,
            # però la pantalla els mostra a part (sense que es puguin triar)
            resposta["absencies_cobertes"] = absencies_cobertes_del_dia(
                dia.institucio, dia.data, horari.absents_coberts
            )
        return resposta
    except MissingXmlError:
        return {"professors": [], "total": 0, "xml_missing": True}


def grups(dia: Dia) -> dict:
    """TOTS els grups de l'XML (no només els visibles), tal com hi són i amb
    les abreviatures aplicades, i la data d'inici de la versió."""
    try:
        horari = dia.horari

        # Detecció: TOTS els grups de l'XML (no només els visibles), perquè el
        # selector de configuració els pugui oferir tots.
        grups_raw = sorted(horari.tots_grups_raw)
        grups_abreviats = sorted(horari.tots_grups)

        # Versió d'XML carregada, per poder-la indicar a la configuració
        xml_data_inici = dia.versio_des_de

        return {
            "grups_raw": grups_raw,
            "grups": grups_abreviats,
            "total_raw": len(grups_raw),
            "total_abreviats": len(grups_abreviats),
            "xml_data_inici": xml_data_inici,
        }
    except MissingXmlError:
        return {"grups_raw": [], "grups": [], "total_raw": 0, "total_abreviats": 0, "xml_missing": True}


def assignatures(dia: Dia) -> dict:
    """Totes les assignatures de l'XML, si hi ha hores sense assignatura
    (`te_buits`), les que tenen grup en alguna hora i la data d'inici de la
    versió."""
    try:
        horari = dia.horari

        # Obtenir totes les assignatures úniques
        assignatures = horari.get_all_subjects()

        # Detectar si hi ha hores amb Subject buit (hores lliures): en aquest cas
        # la config de "no substituir" ha de poder seleccionar l'opció buida.
        te_buits = any(
            not (dades.get("assignatura") or "").strip()
            for dia_hores in horari.horari.values()
            for hora_profs in dia_hores.values()
            for dades in hora_profs.values()
        )

        # Les activitats que tenen grup en alguna hora: a Prioritats, posar-ne
        # una a «No substituir» deixa aquell grup sense professor quan qui la
        # fa falti (l'hora no surt a Substitucions), i la pantalla ho avisa
        amb_grup = {
            (dades.get("assignatura") or "").strip()
            for dia_hores in horari.horari.values()
            for hora_profs in dia_hores.values()
            for dades in hora_profs.values()
            if (dades.get("grup") or "").strip()
        }

        # Versió d'XML carregada, per poder-la indicar a la configuració
        xml_data_inici = dia.versio_des_de

        return {
            "assignatures": sorted(assignatures),
            "total": len(assignatures),
            "te_buits": te_buits,
            "amb_grup": sorted(amb_grup),
            "xml_data_inici": xml_data_inici,
        }
    except MissingXmlError:
        return {"assignatures": [], "total": 0, "xml_missing": True}


# ---------------------------------------------------------------- pujada


def _sha256(cami) -> str:
    sha = hashlib.sha256()
    with open(cami, "rb") as fh:
        for chunk in iter(lambda: fh.read(8192), b""):
            sha.update(chunk)
    return sha.hexdigest()


def _relatiu(cami: Path, data_dir: str) -> str:
    try:
        return str(cami.relative_to(Path(data_dir)))
    except ValueError:
        return str(cami)


def _avisos_xml(institucio: str, versio: XMLVersion | None = None) -> dict:
    """Revisa només dies desats del tram de la versió nova; no modifica cap fila.

    Sense versió nova (XML idèntic), no hi ha res a revisar.
    """
    avisos: list[dict] = []
    recomptes = {"dies": 0, "substitucions": 0, "vigilancies": 0}
    if versio is not None:
        inici = max(versio.data_inici, rellotge.avui())
        final = versio.data_fi or date.max
        with get_data_db_session(institucio, lectura=True) as db:
            dates = SubstitucioRepository.dates_entre(db, inici, final) | VigilanciaRepository.dates_entre(
                db, inici, final
            )
            for data in sorted(dates):
                # El mateix XML nou, també si encara no és vigent avui.
                dia = Dia(data, institucio, versio_xml=versio)
                estat = DiaEscolar(db, dia, estricte=True)
                data_avis = dia.iso
                subs = substituts_no_valids(estat)
                vigs = [p for p in analitza_vigilancies(estat) if p["gravetat"] == "important"]
                avisos.extend(
                    {
                        "data": data_avis,
                        "hora": s["hora"],
                        "professor": s["substitut"],
                        "motiu": s["motiu"],
                        "grup": s.get("classe_grup", ""),
                    }
                    for s in subs
                )
                avisos.extend(
                    {
                        "data": data_avis,
                        "hora": p["hora"],
                        "professor": p["professor"],
                        "tipus": p["tipus"],
                        "missatge": p["missatge"],
                    }
                    for p in vigs
                )
                recomptes["dies"] += bool(subs or vigs)
                recomptes["substitucions"] += len(subs)
                recomptes["vigilancies"] += len(vigs)
    return {"avisos": avisos, "recomptes": recomptes}


def _comprova_horari(horari: GestorHorariWeb, institucio: str, confirma: bool) -> None:
    """L'horari, abans de desar res: el que no s'admet, sempre; el que canvia
    com es llegeix (dies que falten, dies per ordre, un últim professor que no
    hi és), només si no es confirma, i tot en una sola pregunta (el primer
    avís, amb la resta a `seguents`). Després de desar-lo ja no es podria
    tornar a pujar el bo el mateix dia."""
    revisio = horari.revisio_dies()
    if revisio.repetits:
        dies = ",".join(revisio.repetits)
        raise NoValid(
            _(
                "Aquest horari té més d'un dia per a: {dies}. No està admès: a FET, posa el mateix nom als dos dies "
                "o ajunta'ls."
            ).format(dies=dies),
            codi="xml_dies_repetits",
            params={"dies": dies},
        )
    if revisio.massa_dies:
        raise NoValid(
            _(
                "Aquest horari té més de set dies i no se'n reconeixen els noms (per exemple, matí i tarda separats). "
                "No està admès."
            ),
            codi="xml_massa_dies",
        )
    if confirma:
        return
    avisos: list[tuple[str, str, dict]] = []  # (missatge, codi, params)
    if revisio.per_ordre:
        avisos.append(
            (_("No es reconeixen els noms dels dies d'aquest horari: es llegiran per ordre"), "xml_dies_per_ordre", {})
        )
    if revisio.falten:
        dies = ",".join(revisio.falten)
        avisos.append(
            (
                _(
                    "Aquest horari no té aquests dies: {dies}. Aquells dies no hi haurà classes ni substitucions."
                ).format(dies=dies),
                "xml_dies_que_falten",
                {"dies": dies},
            )
        )
    # El límit de Configuració: si no hi és, el lector carrega tots els professors
    with get_data_db_session(institucio, lectura=True) as db:
        ultim = nom_net(ConfiguracioRepository.get(db, "ultim_professor_subs"))
    if ultim and ultim not in horari.tots_professors:
        avisos.append(
            (
                _(
                    "L'últim professor configurat ({professor}) no és en aquest horari: es carregaran tots els "
                    "professors."
                ).format(professor=ultim),
                "xml_sense_ultim_professor",
                {"professor": ultim},
            )
        )
    if avisos:
        (missatge, codi, params), *resta = avisos
        if resta:
            params = {**params, "seguents": [{"codi": c, "params": p} for _m, c, p in resta]}
        raise NoValid(missatge, codi=codi, params=params)


def puja_xml(
    institucio: str, nom_fitxer: str | None, fitxer: BinaryIO, data_inici: date | None, *, confirma: bool = False
) -> dict:
    """
    Desa un XML de FET i el versiona a partir d'una data de vigència.

    `data_inici` (YYYY-MM-DD, per defecte avui) permet **preparar** l'horari d'un curs
    futur sense que passi a ser vigent immediatament: la versió anterior es tanca el dia
    abans, i el punter "actual" (`xml_horari_path`) només es mou si la nova versió ja és
    vigent avui.
    """
    # El nom que envia el navegador només es fa servir per mostrar-lo: el fitxer
    # es desa amb un nom propi. Un nom com "../altra_institucio/teachers.xml"
    # escriuria fora de la carpeta de la institució, i un de coincident amb
    # l'XML actual el sobreescriuria abans d'haver-lo desat a l'històric.
    nom_original = os.path.basename(nom_fitxer or "")
    file_path = None
    try:
        # Validar que és un fitxer XML
        if not nom_original.endswith(".xml"):
            raise NoValid("El fitxer ha de ser XML", codi="xml_extensio")

        # Data de vigència de la nova versió
        vigent_des_de = data_inici or rellotge.avui()

        data_dir = str(get_data_dir_for_institucio(institucio))
        os.makedirs(data_dir, exist_ok=True)

        # Guardar fitxer (temporalment, fins que se'n fa la còpia a l'històric)
        file_path = os.path.join(data_dir, f".pujada_{uuid.uuid4().hex}.xml")

        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(fitxer, buffer)

        # Ha de ser un XML ben format i sense entitats ni referències externes:
        # la resta de l'aplicació el llegeix amb xml.etree, que no es protegeix
        # de tot. Un horari de FET no en fa servir mai.
        try:
            SafeET.parse(file_path)
        except (SafeET.ParseError, DefusedXmlException):
            raise NoValid("El fitxer no és un XML d'horari vàlid", codi="xml_no_valid") from None

        # El mateix lector que utilitza el dia ha d'entendre l'estructura.
        # Sense centre no aplica ni límits ni configuració de grups.
        horari = GestorHorariWeb(file_path)
        if not horari.professors or not any(horari.dies) or not any(horari.hores):
            raise NoValid(
                _("L'XML d'horari ha de contenir almenys un professor, un dia i una hora"),
                codi="xml_estructura_incompleta",
            )
        _comprova_horari(horari, institucio, confirma)

        # Actualitzar configuració amb el nou path i versionar XML
        with get_data_db_session(institucio) as db:
            hash_contingut = _sha256(file_path)

            # Preparar directori d'històric
            history_dir = Path(data_dir) / "xml_history"
            history_dir.mkdir(parents=True, exist_ok=True)

            # Informació de l'XML actual (si existeix)
            current_version = XMLVersionRepository.get_current(db)

            # La cadena de versions ha de ser creixent: no es pot inserir una versió
            # que comenci abans (o el mateix dia) que la vigent.
            if current_version and vigent_des_de <= current_version.data_inici:
                raise NoValid(
                    f"La data de vigència ({vigent_des_de.isoformat()}) ha de ser posterior "
                    f"a la de la versió actual ({current_version.data_inici.isoformat()})",
                    codi="xml_data_no_posterior",
                    params={"data": vigent_des_de.isoformat(), "actual": current_version.data_inici.isoformat()},
                )

            previous_path = ConfiguracioRepository.get(db, "xml_horari_path")

            if previous_path and not os.path.isabs(previous_path):
                previous_path = os.path.join(str(data_dir), previous_path)

            previous_hash = None
            if previous_path and os.path.exists(previous_path):
                previous_hash = _sha256(previous_path)

            # Si és el mateix XML que l'actual, no crear nova versió
            if current_version and current_version.hash_contingut == hash_contingut:
                encadena_i_sincronitza(db, institucio)
                db.commit()
                return {
                    "success": True,
                    "filename": nom_original,
                    "path": current_version.path,
                    "message": "XML idèntic a l'actual; no s'ha creat nova versió",
                    **_avisos_xml(institucio),
                }

            # Si no hi ha versions prèvies, crear versió inicial amb l'XML anterior (si existeix)
            if not current_version and previous_path and previous_hash:
                timestamp_prev = rellotge.ara().strftime("%Y%m%d_%H%M%S")
                history_prev_path = history_dir / f"horari_inicial_{timestamp_prev}_{uuid.uuid4().hex[:8]}.xml"
                shutil.copy2(previous_path, history_prev_path)
                stored_prev_path = _relatiu(history_prev_path, data_dir)

                XMLVersionRepository.create(
                    db, path=stored_prev_path, data_inici=date(2000, 1, 1), hash_contingut=previous_hash
                )
                if previous_hash == hash_contingut:
                    encadena_i_sincronitza(db, institucio)
                    db.commit()

                    return {
                        "success": True,
                        "filename": nom_original,
                        "path": stored_prev_path,
                        "message": "XML idèntic a l'anterior; s'ha creat la versió inicial",
                        **_avisos_xml(institucio),
                    }

            timestamp = rellotge.ara().strftime("%Y%m%d_%H%M%S")
            # El moment per llegir-lo; el sufix, perquè dues pujades del mateix
            # segon no es trepitgin
            history_path = history_dir / f"horari_{timestamp}_{uuid.uuid4().hex[:8]}.xml"
            shutil.copy2(file_path, history_path)
            stored_path = _relatiu(history_path, data_dir)

            nova_versio = XMLVersionRepository.create(
                db, path=stored_path, data_inici=vigent_des_de, hash_contingut=hash_contingut
            )
            # L'anterior es tanca el dia abans que entri en vigor la nova; el
            # punter "actual" només es mou si la nova ja és vigent avui
            encadena_i_sincronitza(db, institucio)
            # Qui no és a l'XML nou, a partir d'aquell dia ja no hi treballa: se'n proposa acabar les absències
            absencies = de_fora_de_l_horari(db, horari.tots_professors, vigent_des_de)
            db.commit()
            es_vigent_avui = vigent_des_de <= rellotge.avui()
            db.refresh(nova_versio)

        # Invalidar cache del horari per forçar recàrrega del nou XML
        invalidar_horari(institucio)
        log.debug(f"✅ Cache del horari invalidada - nou XML carregat: {stored_path}")

        return {
            "success": True,
            "filename": nom_original,
            "path": stored_path,
            "data_inici": vigent_des_de,
            "vigent_avui": es_vigent_avui,
            "message": f"Fitxer '{nom_original}' pujat correctament",
            **absencies,
            **_avisos_xml(institucio, nova_versio),
        }

    finally:
        if file_path and os.path.exists(file_path):
            os.remove(file_path)


# ---------------------------------------------------------------- versions


def encadena_i_sincronitza(db: Session, institucio: str) -> None:
    """Després de canviar les versions de l'XML (pujar, canviar l'inici,
    esborrar, purgar): dates de fi sense forats i professors actius segons
    l'XML d'avui, a la mateixa transacció. El commit és de qui la crida."""
    XMLVersionRepository.encadena(db)
    sincronitza_professors(db, institucio)


def llista_versions(db: Session) -> dict:
    """L'històric d'XMLs del centre, per data d'inici."""
    return {
        "versions": [
            {
                "id": v.id,
                "path": v.path,
                "data_inici": v.data_inici,
                "data_fi": v.data_fi,
                "hash_contingut": v.hash_contingut,
            }
            for v in XMLVersionRepository.list_all(db)
        ]
    }


def versio_per_id(db: Session, version_id: int) -> XMLVersion:
    versio = XMLVersionRepository.get(db, version_id)
    if not versio:
        raise NoTrobat("Versió XML no trobada", codi="versio_xml_no_trobada")
    return versio


def canvia_inici(db: Session, institucio: str, versio: XMLVersion, data_inici: date) -> None:
    """Canvia quan comença una versió; les dates de fi es recalculen totes (el
    dia abans que comenci la següent): no es poden posar a mà."""
    if XMLVersionRepository.comenca_el(db, data_inici, excepte=cast(int, versio.id)):
        raise NoValid("Ja hi ha una altra versió d'XML que comença aquest dia", codi="versio_xml_mateix_dia")

    versio.data_inici = data_inici
    encadena_i_sincronitza(db, institucio)
    db.commit()


def esborra_versio(db: Session, institucio: str, version_id: int) -> None:
    """Esborra una versió i el seu fitxer; les altres s'encadenen de nou
    (sense forats)."""
    versio = versio_per_id(db, version_id)
    path = versio.path
    XMLVersionRepository.delete(db, versio)
    encadena_i_sincronitza(db, institucio)
    db.commit()
    # Després del commit: si fallés, la versió hi seria i el fitxer també
    if path and not XMLVersionRepository.fa_servir(db, path):
        _esborra_fitxer_del_centre(institucio, path)


def _esborra_fitxer_del_centre(institucio: str, path: str) -> None:
    """Només un fitxer de dins de la carpeta del centre (com
    horari.context._resolve_xml_path); el que no hi és, no es toca."""
    carpeta = get_data_dir_for_institucio(institucio).resolve()
    fitxer = (carpeta / path).resolve()
    if not fitxer.is_relative_to(carpeta):
        log.warning("Versió de l'XML amb el fitxer fora de la carpeta del centre: no s'esborra")
        return
    try:
        fitxer.unlink(missing_ok=True)
    except OSError:
        log.warning("No s'ha pogut esborrar el fitxer d'una versió de l'XML", exc_info=True)
