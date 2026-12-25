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
from dataclasses import asdict
from datetime import date, timedelta
from pathlib import Path
from typing import BinaryIO, cast

import defusedxml.ElementTree as SafeET  # type: ignore[import-untyped]
from defusedxml import DefusedXmlException  # type: ignore[import-untyped]
from sqlalchemy.orm import Session

import rellotge
from absencia_coberta.services import absencies_cobertes_del_dia, de_fora_de_l_horari
from configuracio.repositories import ConfiguracioRepository
from dades.repositories import ProfessorsRepository
from database import get_data_db_session, get_data_dir_for_institucio
from errors_domini import MissingXmlError, NoTrobat, NoValid
from horari import fet
from horari.context import cami_del_centre, invalidar_horari
from horari.diferencies import Diferencia, com_a_csv, diferencies, recomptes
from horari.docents import docents_de_l_xml, docents_nomes_a, docents_sense_dades
from horari.domain import Dia
from horari.lector import GestorHorariWeb
from horari.repositories import ProfessorRepository, XMLVersionRepository
from horari.sincronitzacio import sincronitza_professors
from i18n_setup import translate as _
from models import XMLVersion
from prioritats.services import no_cobreix_les_hores_sense_activitat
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
    """Els professors que surten al gestor, per ordre alfabètic."""
    try:
        horari = dia.horari
    except MissingXmlError:
        return {"professors": [], "xml_missing": True}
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


def _docents_futurs(db: Session, dia: Dia, coneguts: set[str]) -> list[dict]:
    """Els que només són a un horari que comença després de `dia`, amb la data
    d'inici (del primer on surten)."""
    futurs: dict[str, dict] = {}
    for versio in XMLVersionRepository.list_all(db):
        if versio.data_inici <= dia.data:
            continue
        try:
            docents = docents_de_l_xml(cami_del_centre(dia.institucio, versio.path) or "")
        except (OSError, ET.ParseError):
            log.warning("Un horari futur no es pot llegir: no se'n mostren els docents", exc_info=True)
            continue
        for docent in docents:
            if docent["nom"] not in coneguts:
                futurs.setdefault(docent["nom"], {**docent, "des_de": versio.data_inici})
    return list(futurs.values())


def tots_els_professors(db: Session, dia: Dia) -> dict:
    """TOTS els professors de l'XML, també els que no surten al gestor. Els que
    només són a un horari futur, a part (`professors_futurs`), si n'hi ha."""
    resposta = _tots_els_del_dia(dia)
    if futurs := _docents_futurs(db, dia, set(resposta["professors"])):
        resposta["professors_futurs"] = futurs
    return resposta


def _tots_els_del_dia(dia: Dia) -> dict:
    try:
        professors_ordenats = docents_de_l_xml(dia.horari.xml_path)

        # Llista plana ordenada alfabèticament (compatibilitat: professors de baixa)
        professors = sorted(p["nom"] for p in professors_ordenats)

        return {"professors": professors, "professors_ordenats": professors_ordenats, "total": len(professors)}
    except MissingXmlError:
        return {"professors": [], "total": 0, "xml_missing": True}


def professors_del_dia(dia: Dia, *, inclou_absencies: bool) -> dict:
    """Els professors que surten al gestor i, si es demanen, a part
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
    versió. De l'horari amb tothom (dels que surten al gestor): el
    catàleg de Prioritats no canvia perquè algú tingui una absència coberta."""
    try:
        horari = dia.horari_amb_tothom

        # Les assignatures úniques; si hi ha hores amb Subject buit (hores lliures),
        # la config de "no substituir" ha de poder seleccionar l'opció buida; i les
        # activitats que tenen grup en alguna hora: a Prioritats, posar-ne una a
        # «No substituir» deixa aquell grup sense professor quan qui la fa falti
        # (l'hora no surt a Substitucions), i la pantalla ho avisa
        assignatures: set[str] = set()
        amb_grup: set[str] = set()
        te_buits = False
        for dia_hores in horari.horari.values():
            for hora_profs in dia_hores.values():
                for dades in hora_profs.values():
                    assignatura = dades.get("assignatura") or ""
                    if assignatura:
                        assignatures.add(assignatura)
                    te_buits = te_buits or not assignatura.strip()
                    if (dades.get("grup") or "").strip():
                        amb_grup.add(assignatura.strip())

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


def _comprova_horari(horari: GestorHorariWeb, confirma: bool) -> None:
    """L'horari, abans de desar res: el que no s'admet, sempre; el que canvia
    com es llegeix (dies que falten, desconeguts o per ordre), només si no es confirma, i tot en una sola pregunta (el primer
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
    if revisio.desconeguts:
        noms = ", ".join(revisio.desconeguts)
        avisos.append(
            (
                _(
                    "No es reconeixen aquests noms de dia de l'horari: {noms}. Les classes d'aquells dies no es "
                    "tindran en compte."
                ).format(noms=noms),
                "xml_dies_desconeguts",
                {"noms": noms},
            )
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
    if avisos:
        (missatge, codi, params), *resta = avisos
        if resta:
            params = {**params, "seguents": [{"codi": c, "params": p} for _m, c, p in resta]}
        raise NoValid(missatge, codi=codi, params=params)


def _docents_nous(
    db: Session, institucio: str, horari: GestorHorariWeb, anterior: XMLVersion, nova: XMLVersion
) -> list[dict[str, str]]:
    """Els docents que el centre no havia tingut mai, en l'ordre de l'XML: la
    pantalla pregunta quins han de sortir al gestor (per defecte, tots). Els
    coneguts són els de la versió anterior, els històrics i els que ja són fora;
    no els que només han quedat a la llista, sense cap dada."""
    restes = docents_sense_dades(db, institucio, [int(nova.id)])
    coneguts = (ProfessorRepository.noms(db) - restes) | set(ConfiguracioRepository.docents_fora(db))
    cami = cami_del_centre(institucio, anterior.path)
    if cami and os.path.exists(cami):
        coneguts |= set(GestorHorariWeb(cami).tots_professors)
    return [docent for docent in docents_de_l_xml(horari.xml_path) if docent["nom"] not in coneguts]


def puja_xml(
    institucio: str, nom_fitxer: str | None, fitxer: BinaryIO, data_inici: date | None, *, confirma: bool = False
) -> dict:
    """
    Desa un XML de FET (o un .fet amb l'horari fet) i el versiona a partir d'una data de vigència.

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
        # Un .fet es converteix a l'XML dels professors; a partir d'aquí, tot és igual
        if not nom_original.endswith((".xml", ".fet")):
            raise NoValid("El fitxer ha de ser un .xml o un .fet", codi="xml_extensio")

        # Data de vigència de la nova versió
        vigent_des_de = data_inici or rellotge.avui()

        data_dir = str(get_data_dir_for_institucio(institucio))
        os.makedirs(data_dir, exist_ok=True)

        # Guardar fitxer (temporalment, fins que se'n fa la còpia a l'històric)
        file_path = os.path.join(data_dir, f".pujada_{uuid.uuid4().hex}.xml")

        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(fitxer, buffer)
        if nom_original.endswith(".fet"):
            fet.converteix(file_path)

        # Ha de ser un XML ben format i sense entitats ni referències externes:
        # la resta de l'aplicació el llegeix amb xml.etree, que no es protegeix
        # de tot. Un horari de FET no en fa servir mai.
        try:
            arrel = SafeET.parse(file_path).getroot()
        except (SafeET.ParseError, DefusedXmlException):
            raise NoValid("El fitxer no és un XML d'horari vàlid", codi="xml_no_valid") from None
        except (LookupError, ValueError):
            # Una codificació declarada que no existeix o que el lector no admet (p. ex. shift_jis)
            raise NoValid(
                "La codificació del fitxer XML no és compatible; desa'l en UTF-8", codi="xml_codificacio_no_valida"
            ) from None

        if not _estructura_de_fet(arrel):
            raise NoValid(
                "L'XML no té l'estructura d'un horari de FET: cada hora amb nom, sense professors repetits "
                "ni dues activitats diferents a la mateixa hora d'un professor",
                codi="xml_estructura_no_valida",
            )
        # El mateix lector que utilitza el dia ha d'entendre l'estructura.
        # Sense centre no aplica cap configuració.
        horari = GestorHorariWeb(file_path)
        if not horari.professors or not any(horari.dies) or not any(horari.hores):
            raise NoValid(
                _("L'XML d'horari ha de contenir almenys un professor, un dia i una hora"),
                codi="xml_estructura_incompleta",
            )
        _comprova_horari(horari, confirma)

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

            # Un camí heretat de fora de la carpeta del centre no es copia a l'històric
            previous_path = ConfiguracioRepository.get(db, "xml_horari_path")
            previous_path = cami_del_centre(institucio, previous_path) if previous_path else None

            previous_hash = None
            if previous_path and os.path.exists(previous_path):
                previous_hash = _sha256(previous_path)

            # Si és el mateix XML que l'actual (o que l'heretat), no es crea cap versió nova
            identica = None
            if current_version and current_version.hash_contingut == hash_contingut:
                identica = (current_version, "identic_actual")

            # Si no hi ha versions prèvies, crear versió inicial amb l'XML anterior (si existeix)
            if not current_version and previous_path and previous_hash:
                timestamp_prev = rellotge.ara().strftime("%Y%m%d_%H%M%S")
                history_prev_path = history_dir / f"horari_inicial_{timestamp_prev}_{uuid.uuid4().hex[:8]}.xml"
                shutil.copy2(previous_path, history_prev_path)
                stored_prev_path = _relatiu(history_prev_path, data_dir)

                inicial = XMLVersionRepository.create(
                    db, path=stored_prev_path, data_inici=date(2000, 1, 1), hash_contingut=previous_hash
                )
                if previous_hash == hash_contingut:
                    identica = (inicial, "identic_anterior")

            if identica:
                versio, resultat = identica
                encadena_i_sincronitza(db, institucio)
                db.commit()
                return {
                    "success": True,
                    "filename": nom_original,
                    "path": versio.path,
                    "resultat": resultat,
                    "versio_id": versio.id,
                    "docents_nous": [],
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
            if not current_version and not previous_hash:
                no_cobreix_les_hores_sense_activitat(db)
            # L'anterior es tanca el dia abans que entri en vigor la nova; el
            # punter "actual" només es mou si la nova ja és vigent avui
            encadena_i_sincronitza(db, institucio)
            # Qui no és a l'XML nou, a partir d'aquell dia ja no hi treballa: se'n proposa acabar les absències
            absencies = de_fora_de_l_horari(db, horari.tots_professors, vigent_des_de)
            docents_nous = (
                _docents_nous(db, institucio, horari, current_version, nova_versio) if current_version else []
            )
            db.commit()
            es_vigent_avui = vigent_des_de <= rellotge.avui()
            db.refresh(nova_versio)
            # Què canvia respecte de la versió que substitueix (després del commit:
            # la lectura del centre obre les seves sessions). La versió ja és
            # desada: si no es pot comparar (p. ex. falta el fitxer de l'anterior),
            # la pujada és bona i la pantalla avisa que no s'ha comparat.
            try:
                canvis = diferencies_de_versio(db, institucio, nova_versio)
                no_comparades = False
            except Exception:
                log.warning("No s'ha pogut comparar l'horari nou amb l'anterior", exc_info=True)
                canvis, no_comparades = None, True

        # Invalidar cache del horari per forçar recàrrega del nou XML
        invalidar_horari(institucio)
        log.debug(f"✅ Cache del horari invalidada - nou XML carregat: {stored_path}")

        return {
            "success": True,
            "filename": nom_original,
            "path": stored_path,
            "data_inici": vigent_des_de,
            "vigent_avui": es_vigent_avui,
            "resultat": "nou",
            "versio_id": nova_versio.id,
            "diferencies": _resum_diferencies(*canvis) if canvis else None,
            "diferencies_no_comparades": no_comparades,
            "docents_nous": docents_nous,
            **absencies,
            **_avisos_xml(institucio, nova_versio),
        }

    finally:
        if file_path and os.path.exists(file_path):
            os.remove(file_path)


# ---------------------------------------------------------------- versions


def encadena_i_sincronitza(db: Session, institucio: str) -> list[str]:
    """Després de canviar les versions de l'XML (pujar, canviar l'inici,
    esborrar, purgar): dates de fi sense forats i professors actius segons
    l'XML d'avui, a la mateixa transacció. El commit és de qui la crida.
    Retorna els docents que ja no sortien enlloc i s'han esborrat."""
    XMLVersionRepository.encadena(db)
    return sincronitza_professors(db, institucio)


def llista_versions(db: Session) -> dict:
    """L'històric d'XMLs del centre, per data d'inici, amb la versió que
    substitueix cadascuna (versio_anterior), triada de la mateixa llista."""
    versions = XMLVersionRepository.list_all(db)
    return {
        "versions": [
            {
                "id": v.id,
                "path": v.path,
                "data_inici": v.data_inici,
                "data_fi": v.data_fi,
                "hash_contingut": v.hash_contingut,
                "anterior_id": anterior.id if (anterior := _anterior_de_la_llista(versions[:i], v)) else None,
            }
            for i, v in enumerate(versions)
        ]
    }


def _anterior_de_la_llista(abans: list[XMLVersion], versio: XMLVersion) -> XMLVersion | None:
    """Com versio_anterior, sense consulta: de les versions que comencen abans
    (`abans`), la de data d'inici més tardana que cobreix la vigília. La
    primera no en té (ni cal calcular la vigília de la data mínima)."""
    if not abans:
        return None
    vigilia = versio.data_inici - timedelta(days=1)
    cobreixen = [w for w in abans if w.data_inici <= vigilia and (w.data_fi is None or w.data_fi >= vigilia)]
    return max(cobreixen, key=lambda w: w.data_inici) if cobreixen else None


# ---------------------------------------------------------------- diferències


# Les que surten a la resposta de la pujada; la resta, al CSV
PRIMERES_DIFERENCIES = 20


def _estructura_de_fet(arrel: ET.Element) -> bool:
    """El que el lector no pot llegir bé, i abans es desava amb un 200: una arrel que no és
    d'un horari de professors de FET (n'hi ha de dues menes), una hora sense nom, dos
    professors amb el mateix nom net, o dues activitats diferents a la mateixa franja
    (dia i hora) d'un professor (la segona trepitjava la primera). Als XML reals, 0 casos."""
    if arrel.tag not in ("Teachers_Timetable", "Teachers"):
        return False
    noms = [nom for teacher in arrel.findall("Teacher") if (nom := nom_net(teacher.get("name", "")))]
    if len(set(noms)) < len(noms):
        return False
    for teacher in arrel.findall("Teacher"):
        franges: dict[tuple[str, str], list] = {}
        for day in teacher.findall("Day"):
            for hour in day.findall("Hour"):
                if not (hora := hour.get("name", "").strip()):
                    return False
                contingut = sorted((elem.tag, nom_net(elem.get("name", ""))) for elem in hour)
                anterior = franges.setdefault((day.get("name", "").strip(), hora), contingut)
                if anterior and contingut and anterior != contingut:
                    return False
    return True


def versio_anterior(db: Session, versio: XMLVersion) -> XMLVersion | None:
    """La versió que `versio` substitueix: la vigent el dia abans que comenci
    (la cadena de versions no té forats ni encavalcaments)."""
    return XMLVersionRepository.get_for_date(db, versio.data_inici - timedelta(days=1))


def _lectura_del_centre(db: Session, institucio: str, versio: XMLVersion) -> GestorHorariWeb:
    """L'horari d'una versió tal com el llegeix l'aplicació (sense els docents
    que no surten al gestor i amb els grups del centre)."""
    cami = cami_del_centre(institucio, versio.path)
    if cami is None:
        raise MissingXmlError(institucio, versio.path)
    return GestorHorariWeb(cami, ConfiguracioRepository.docents_fora(db), institucio)


def diferencies_de_versio(
    db: Session, institucio: str, versio: XMLVersion
) -> tuple[XMLVersion, list[Diferencia]] | None:
    """La versió que `versio` substitueix i les diferències; None si no en
    substitueix cap (la primera)."""
    anterior = versio_anterior(db, versio)
    if anterior is None:
        return None
    vell, nou = _lectura_del_centre(db, institucio, anterior), _lectura_del_centre(db, institucio, versio)
    return anterior, diferencies(vell, nou)


def _resum_diferencies(anterior: XMLVersion, files: list[Diferencia]) -> dict:
    return {
        "anterior": {"id": anterior.id, "data_inici": anterior.data_inici},
        "recomptes": recomptes(files),
        "primeres": [asdict(f) for f in files[:PRIMERES_DIFERENCIES]],
    }


def csv_diferencies(db: Session, institucio: str, version_id: int) -> tuple[str, str]:
    """(nom del fitxer, CSV) de totes les diferències d'una versió amb la que
    substitueix. Res al registre: porta noms de professors."""
    versio = versio_per_id(db, version_id)
    canvis = diferencies_de_versio(db, institucio, versio)
    if canvis is None:
        raise NoTrobat("Aquesta versió no en substitueix cap altra", codi="versio_sense_anterior")
    return f"horari-diferencies-{versio.data_inici.isoformat()}.csv", com_a_csv(canvis[1])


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


def docents_que_en_depenen(db: Session, institucio: str, version_id: int) -> list[dict]:
    """Els docents que només són a aquesta versió i tenen registres: en
    esborrar-la, el nom i els registres es quedarien si no es treuen."""
    versio_per_id(db, version_id)
    docents = ProfessorsRepository.registres(db, docents_nomes_a(db, institucio, version_id))
    return [docent for docent in docents if docent["registres"]]


def esborra_versio(db: Session, institucio: str, version_id: int, *, amb_docents: bool = False) -> None:
    """Esborra una versió i el seu fitxer; les altres s'encadenen de nou
    (sense forats). Si l'horari s'havia pujat per error, els docents sense cap
    registre se'n van amb ell i, `amb_docents`, també els que en tenen."""
    versio = versio_per_id(db, version_id)
    path = versio.path
    if amb_docents:
        ProfessorsRepository.esborra_registres(db, docents_nomes_a(db, institucio, version_id))
    XMLVersionRepository.delete(db, versio)
    encadena_i_sincronitza(db, institucio)
    db.commit()
    # Després del commit: si fallés, la versió hi seria i el fitxer també
    if path and not XMLVersionRepository.fa_servir(db, path):
        esborra_fitxer_del_centre(institucio, path)


def esborra_fitxer_del_centre(institucio: str, path: str) -> bool:
    """Si l'ha esborrat. Només un fitxer de dins de la carpeta del centre (com
    horari.context._resolve_xml_path); el que no hi és, no es toca."""
    carpeta = get_data_dir_for_institucio(institucio).resolve()
    fitxer = (carpeta / path).resolve()
    if not fitxer.is_relative_to(carpeta):
        log.warning("Versió de l'XML amb el fitxer fora de la carpeta del centre: no s'esborra")
        return False
    try:
        fitxer.unlink(missing_ok=True)
        return True
    except OSError:
        log.warning("No s'ha pogut esborrar el fitxer d'una versió de l'XML", exc_info=True)
        return False
