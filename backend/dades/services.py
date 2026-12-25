"""
Servei de governança de dades (RGPD): esborrar i anonimitzar, en un únic lloc.

- Per dates: `analitzar_purga` (només lectura) diu tot el que hi ha en un interval i
  `executar_purga` n'esborra el que es tria, tornant-ho a calcular al servidor.
- Per docent: `reanomena_professor` conserva els registres amb un altre nom;
  `esborra_professors` els treu. Només els que no són a l'horari d'avui ni a cap de futur.
- Restes: noms sense cap dada i fitxers d'horari que no són de cap versió.

Els PDF no es desen enlloc: no n'hi ha cap per purgar.
"""

import contextlib
import json
import logging
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from datetime import date
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from configuracio.repositories import ConfiguracioRepository
from dades.repositories import CLAU_ULTIM_HORARI, ProfessorsRepository, PurgaRepository
from dades.schemas import ExecutarPurgaRequest
from database import get_data_dir_for_institucio
from errors_domini import NoValid
from horari.context import invalidar_horari
from horari.docents import (
    docents_amb_horari,
    docents_de_l_xml,
    docents_per_horari,
    docents_sense_dades,
    treu_docents_sense_dades,
)
from horari.repositories import XMLVersionRepository
from horari.services import encadena_i_sincronitza, esborra_fitxer_del_centre
from ordre_curs import natural

log = logging.getLogger(__name__)


def llista_professors_db(db: Session, institucio: str) -> list[dict]:
    """Els professors de la BD, amb els seus registres, els horaris desats que en
    porten el nom i, si no es poden tocar, per què. Primer els que sí."""
    amb_horari = docents_amb_horari(db, institucio)
    horaris = docents_per_horari(db, institucio) or []

    def estat(nom: str) -> dict:
        if amb_horari is None:
            return {"horari": "illegible", "des_de": None}
        if nom not in amb_horari:
            return {"horari": None, "des_de": None}
        des_de = amb_horari[nom]
        return {"horari": "futur" if des_de else "avui", "des_de": des_de}

    professors = [
        {
            **docent,
            **estat(docent["nom"]),
            "horaris": [inici for inici, noms in horaris if inici and docent["nom"] in noms],
        }
        for docent in ProfessorsRepository.registres(db, ProfessorsRepository.noms(db))
    ]
    return sorted(professors, key=lambda p: p["horari"] is not None)  # estable: dins, per nom


def _comprova_que_es_poden_tocar(db: Session, institucio: str, noms: Iterable[str]) -> None:
    """Existeixen i no són a l'horari d'avui ni a cap de futur."""
    coneguts = ProfessorsRepository.noms(db)
    amb_horari = docents_amb_horari(db, institucio)
    for nom in noms:
        if nom not in coneguts:
            raise NoValid(
                f"No existeix cap professor amb el nom «{nom}».", codi="professor_inexistent", params={"nom": nom}
            )
        if amb_horari is None:
            raise NoValid(
                "L'horari d'avui o un de futur no es pot llegir: no se sap quins docents hi són. Torna'l a pujar.",
                codi="horari_illegible",
            )
        if nom in amb_horari:
            raise NoValid(
                f"«{nom}» és a l'horari d'avui o a un de futur: no es pot reanomenar ni esborrar. "
                "Fes el canvi a FET i torna a pujar l'horari.",
                codi="professor_a_l_horari",
                params={"nom": nom},
            )


def reanomena_professor(db: Session, institucio: str, nom_actual: str, nom_nou: str) -> dict[str, int]:
    """
    Reanomena (anonimitza) un professor a TOTES les taules on apareix el nom.

    No es permet si és a l'horari d'avui o a un de futur: la sincronització
    amb l'XML tornaria a crear el nom original i partiria el seu històric.

    Conserva els registres (i la càrrega de treball dels altres professors
    implicats); només substitueix la identitat.
    """
    nom_actual = (nom_actual or "").strip()
    nom_nou = (nom_nou or "").strip()

    if not nom_actual or not nom_nou:
        raise NoValid("Cal indicar el nom actual i el nom nou.", codi="noms_buits")
    if nom_actual == nom_nou:
        raise NoValid("El nom nou ha de ser diferent de l'actual.", codi="mateix_nom")

    _comprova_que_es_poden_tocar(db, institucio, [nom_actual])
    if ProfessorsRepository.get_by_nom(db, nom_nou):
        raise NoValid(f"Ja existeix un professor amb el nom «{nom_nou}».", codi="nom_existent", params={"nom": nom_nou})

    counts = ProfessorsRepository.reanomena_registres(db, nom_actual, nom_nou)
    treu_docents_sense_dades(db, institucio)  # el nom antic també pot ser a `docents_fora`
    db.commit()
    return counts


def esborra_professors(db: Session, institucio: str, noms: Iterable[str]) -> dict:
    """Treu del tot aquests professors, tots o cap (ProfessorsRepository.esborra_registres)."""
    noms = sorted(set(noms), key=natural)
    _comprova_que_es_poden_tocar(db, institucio, noms)
    files = ProfessorsRepository.esborra_registres(db, noms)
    # De la llista se'n van encara que un horari antic en porti el nom; de `docents_fora`, només si cap no el porta
    ProfessorsRepository.esborra(db, noms)
    treu_docents_sense_dades(db, institucio)
    db.commit()
    return {"docents": noms, "files": files}


def _fitxers_sobrants(db: Session, institucio: str) -> list[Path]:
    """Els XML de la carpeta del centre que no són de cap versió ni l'horari actual
    (d'abans del 31/10/2026, esborrar una versió no n'esborrava el fitxer)."""
    carpeta = get_data_dir_for_institucio(institucio).resolve()
    paths = [v.path for v in XMLVersionRepository.list_all(db)]
    paths.append(ConfiguracioRepository.get(db, "xml_horari_path") or "")
    en_us = {(carpeta / path).resolve() for path in paths if path}
    return [
        fitxer
        for patro in ("*.xml", "xml_history/*.xml")
        for fitxer in sorted(carpeta.glob(patro))
        # Els que comencen amb un punt són d'una pujada que s'està fent
        if not fitxer.name.startswith(".") and fitxer.is_file() and fitxer.resolve() not in en_us
    ]


def _compta_docents(fitxer: Path) -> int | None:
    try:
        return len(docents_de_l_xml(str(fitxer)))
    except (OSError, ET.ParseError):
        return None


def restes(db: Session, institucio: str) -> dict:
    """El que ja no és enlloc: noms sense cap registre ni horari, i fitxers sense versió."""
    carpeta = get_data_dir_for_institucio(institucio).resolve()
    return {
        "docents": sorted(docents_sense_dades(db, institucio), key=natural),
        "fitxers": [
            {
                "path": fitxer.relative_to(carpeta).as_posix(),
                "data": date.fromtimestamp(fitxer.stat().st_mtime),
                "docents": _compta_docents(fitxer),
            }
            for fitxer in _fitxers_sobrants(db, institucio)
        ],
    }


def esborra_restes(db: Session, institucio: str, docents: Iterable[str], fitxers: Iterable[str]) -> dict[str, int]:
    """Les triades que encara ho són: es tornen a calcular aquí, no es fia del client."""
    carpeta = get_data_dir_for_institucio(institucio).resolve()
    sobrants = {fitxer.relative_to(carpeta).as_posix() for fitxer in _fitxers_sobrants(db, institucio)}
    noms = treu_docents_sense_dades(db, institucio, docents)
    db.commit()
    esborrats = sum(esborra_fitxer_del_centre(institucio, path) for path in sorted(sobrants & set(fitxers)))
    return {"docents": len(noms), "fitxers": esborrats}


CLAU_DATES_PLANIFICADOR = "scheduler_selected_dates"


def _json_config(db: Session, clau: str) -> Any:
    try:
        return json.loads(ConfiguracioRepository.get(db, clau) or "null")
    except ValueError:
        return None


def _dates_iso(valors: Iterable[object] | None) -> list[date]:
    dates = []
    for v in valors or []:
        with contextlib.suppress(ValueError):
            dates.append(date.fromisoformat(str(v)[:10]))
    return dates


def _planificador(db: Session, data_inici: date, data_final: date) -> dict:
    """El que el planificador recorda de l'interval: les dates triades que hi
    cauen i l'últim horari desat si en toca alguna data (s'esborra sencer)."""

    def dins(d: date) -> bool:
        return data_inici <= d <= data_final

    dates = _dates_iso(_json_config(db, CLAU_DATES_PLANIFICADOR))

    ultim = _json_config(db, CLAU_ULTIM_HORARI)
    ultim_horari = None
    if isinstance(ultim, dict):
        horari = (ultim.get("resultat") or {}).get("horari") or {}
        # Cada dia porta la seva data (el planificador només genera amb dates)
        dates_horari = _dates_iso(dia.get("data") for dia in horari.get("dies") or [] if isinstance(dia, dict))
        if any(dins(d) for d in dates_horari):
            ultim_horari = {
                "desat": ultim.get("desat"),
                "dates": sorted(dates_horari),
                "s_esten_fora": not all(dins(d) for d in dates_horari),
            }
    return {
        "dates_seleccionades": sum(1 for d in dates if dins(d)),
        "ultim_horari": ultim_horari,
    }


def analitzar_purga(db: Session, data_inici: date, data_final: date) -> dict:
    """
    MANIFEST (només lectura) de tot el que eliminaria una purga de l'interval
    [data_inici, data_final] (inclòs). No esborra res.
    """
    if data_inici > data_final:
        raise NoValid("La data d'inici no pot ser posterior a la data final.", codi="interval_invertit")

    # --- Registres de BD (per columna 'data'; absències cobertes que se solapen) ---
    bd = PurgaRepository.compta(db, data_inici, data_final)

    # --- Versions d'XML que se solapen amb l'interval ---
    # Es retornen dades estructurades (flags); la presentació dels avisos la fa
    # el frontend a partir d'aquests flags (i18n).
    xml_versions: list[dict] = []
    # La que el lector fa servir avui, encara que ja tingui data de fi (hi ha una
    # versió posterior programada): esborrar-la canviaria l'horari d'avui
    vigent = XMLVersionRepository.vigent(db)
    for v in XMLVersionRepository.list_all(db):
        v_fi = v.data_fi  # None = versió oberta/activa
        solapa = (v.data_inici <= data_final) and (v_fi is None or v_fi >= data_inici)
        if not solapa:
            continue
        activa = v_fi is None or (vigent is not None and v.id == vigent.id)
        s_esten_fora = activa or (v.data_inici < data_inici) or (v_fi is not None and v_fi > data_final)
        # Només s'esborren automàticament les versions 100% contingudes dins
        # l'interval. Les que s'estenen fora (o l'activa) es mantenen bloquejades
        # per no afectar dates de fora de l'interval ni deixar l'app sense horari.
        xml_versions.append(
            {
                "id": v.id,
                "path": v.path,
                "data_inici": v.data_inici,
                "data_fi": v_fi,
                "activa": activa,
                "s_esten_fora": s_esten_fora,
                "bloquejat": s_esten_fora,
            }
        )

    # Les baixes que toquen l'interval s'esborren senceres: el detall permet
    # avisar de les que s'estenen fora.
    baixes = [
        {
            "professor": b.professor,
            "data_inici": b.data_inici,
            "data_final": b.data_final,
            "s_esten_fora": b.data_inici < data_inici or b.data_final > data_final,
        }
        for b in PurgaRepository.absencies_cobertes(db, data_inici, data_final)
    ]

    total_bd = sum(bd.values())
    return {
        "interval": {"inici": data_inici, "final": data_final},
        "bd": bd,
        "total_bd": total_bd,
        "baixes": baixes,
        "planificador": _planificador(db, data_inici, data_final),
        "xml_versions": xml_versions,
    }


def executar_purga(db: Session, institucio: str, req: ExecutarPurgaRequest) -> dict:
    """
    Esborra de l'interval (inclòs) el que diu `req.que` i les `req.versions`
    de l'XML. És irreversible: cal `confirmar`.

    - Substitucions, vigilàncies i grups alliberats amb data dins l'interval, i
      baixes que hi solapin.
    - Versions d'XML 100% contingudes dins l'interval (fila + fitxer al disc);
      les bloquejades (l'activa o les que s'estenen fora) no es toquen mai.
    - Planificador: les dates triades de dins l'interval i l'últim horari desat
      si en toca alguna (sencer).

    Els docents que ja no surten enlloc se'n van sols. Retorna un informe del
    que s'ha esborrat realment.
    """
    if not req.confirmar:
        raise NoValid("Cal confirmar l'operació (confirmar=true). És irreversible.", codi="purga_sense_confirmar")

    data_inici, data_final = req.data_inici, req.data_final
    # El manifest és la font de veritat: es recalcula al servidor, no es fia del
    # client, i determina quines versions d'XML es toquen.
    manifest = analitzar_purga(db, data_inici, data_final)

    # --- Registres de BD ---
    bd_esborrat = PurgaRepository.esborra(db, data_inici, data_final, req.que)

    errors: list[str] = []

    # --- Versions d'XML no bloquejades: fila + fitxer al disc ---
    data_dir = None
    try:
        if institucio:
            data_dir = get_data_dir_for_institucio(institucio)
    except Exception:
        # A la resposta, només el missatge; el detall (pot portar camins del servidor), al registre
        log.warning("Purga: no s'han pogut resoldre les carpetes del centre", exc_info=True)
        errors.append("No s'han pogut resoldre les carpetes de la institució")

    # Els fitxers s'esborren després del commit: si la BD fallés, les versions
    # i els fitxers hi serien tots dos
    fitxers_xml: list[tuple[Path, str]] = []  # (camí, path de la versió)

    ids_esborrar = [v["id"] for v in manifest["xml_versions"] if not v["bloquejat"] and v["id"] in req.versions]
    xml_esborrats: list[dict] = []
    if ids_esborrar:
        # Paths que es conserven (per no esborrar un fitxer compartit amb una
        # versió que es manté).
        paths_conservats = PurgaRepository.paths_xml_excepte(db, ids_esborrar)
        for v in PurgaRepository.versions_xml(db, ids_esborrar):
            if data_dir is not None and v.path and v.path not in paths_conservats:
                carpeta = data_dir.resolve()
                fpath = (carpeta / v.path).resolve()
                if not fpath.is_relative_to(carpeta):
                    # Només els fitxers del centre (com a horari.context._resolve_xml_path)
                    errors.append(f"XML {v.path}: fora de la carpeta del centre, no s'esborra")
                else:
                    fitxers_xml.append((fpath, v.path))
            xml_esborrats.append(
                {
                    "id": v.id,
                    "data_inici": v.data_inici,
                    "data_fi": v.data_fi,
                }
            )
            XMLVersionRepository.delete(db, v)

    # --- Planificador d'exàmens ---
    planificador = (
        manifest["planificador"] if "planificador" in req.que else {"dates_seleccionades": 0, "ultim_horari": None}
    )
    if planificador["dates_seleccionades"]:
        queden = [
            d.isoformat()
            for d in _dates_iso(_json_config(db, CLAU_DATES_PLANIFICADOR))
            if not data_inici <= d <= data_final
        ]
        PurgaRepository.canvia_configuracio(db, CLAU_DATES_PLANIFICADOR, json.dumps(queden))
    if planificador["ultim_horari"]:
        PurgaRepository.esborra_configuracio(db, CLAU_ULTIM_HORARI)

    # Amb versions esborrades, les que queden s'encadenen de nou (sense forats) i els
    # professors actius tornen a ser els de l'XML d'avui
    docents_esborrats = (encadena_i_sincronitza if xml_esborrats else treu_docents_sense_dades)(db, institucio)
    db.commit()
    if xml_esborrats:
        # Com en pujar un XML: fora de la memòria cau els horaris del centre
        invalidar_horari(institucio)

    for fpath, path in fitxers_xml:
        try:
            if fpath.exists():
                fpath.unlink()
        except OSError:
            log.warning("Purga: no s'ha pogut esborrar un XML", exc_info=True)
            errors.append(f"XML {path}: no s'ha pogut esborrar")

    return {
        "interval": manifest["interval"],
        "planificador": {
            "dates_tretes": planificador["dates_seleccionades"],
            "ultim_horari_esborrat": planificador["ultim_horari"] is not None,
        },
        "bd": bd_esborrat,
        "total_bd": sum(bd_esborrat.values()),
        "xml_esborrats": xml_esborrats,
        "docents_esborrats": docents_esborrats,
        "errors": errors,
    }
