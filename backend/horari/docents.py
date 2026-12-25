"""En quins horaris desats (XML) surt cada docent, i quins ja no surten enlloc."""

import json
import logging
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from datetime import date

from sqlalchemy.orm import Session

import rellotge
from configuracio.repositories import ConfiguracioRepository
from dades.repositories import ProfessorsRepository
from horari.context import cami_del_centre
from horari.repositories import XMLVersionRepository
from ordre_curs import natural
from textos import nom_net

log = logging.getLogger(__name__)


def docents_de_l_xml(xml_path: str) -> list[dict[str, str]]:
    """Tots, en l'ordre de l'XML, amb el nom net i el cru (els espais inicials,
    que a FET distingeixen secundària de primària)."""
    arrel = ET.parse(xml_path).getroot()  # noqa: S314 validat amb defusedxml en pujar-lo
    docents = []
    for teacher in arrel.findall("Teacher"):
        nom_cru = teacher.get("name", "")
        if nom := nom_net(nom_cru):
            docents.append({"nom": nom, "nom_cru": nom_cru})
    return docents


def _noms(institucio: str, path: str) -> set[str]:
    return {d["nom"] for d in docents_de_l_xml(cami_del_centre(institucio, path) or "")}


def docents_per_horari(
    db: Session, institucio: str, sense_versions: Iterable[int] = ()
) -> list[tuple[date | None, set[str]]] | None:
    """(data d'inici, noms) de cada horari desat; sense data, el d'un centre antic
    que encara no té versions. None si n'hi ha cap que no es pot llegir: llavors no
    se sap qui hi és i no es pot esborrar ningú."""
    treure = set(sense_versions)
    versions = XMLVersionRepository.list_all(db)
    horaris: list[tuple[date | None, str]] = [(v.data_inici, v.path) for v in versions if v.id not in treure]
    if not versions and (path := ConfiguracioRepository.get(db, "xml_horari_path")):
        horaris = [(None, path)]
    try:
        return [(inici, _noms(institucio, path)) for inici, path in horaris]
    except (OSError, ET.ParseError):
        log.warning("Un horari desat no es pot llegir: no s'esborra cap docent", exc_info=True)
        return None


def docents_amb_horari(db: Session, institucio: str) -> dict[str, date | None] | None:
    """Els docents del gestor que són a l'horari d'avui (sense data) o a un de futur
    (la data d'inici del primer): no es poden reanomenar ni esborrar, perquè la
    sincronització els tornaria a crear. None si algun horari no es pot llegir."""
    vigent = XMLVersionRepository.vigent(db)
    versions: list[tuple[date | None, str]] = [(None, vigent.path)] if vigent else []
    versions += [(v.data_inici, v.path) for v in XMLVersionRepository.list_all(db) if v.data_inici > rellotge.avui()]
    if not vigent and (path := ConfiguracioRepository.get(db, "xml_horari_path")):
        versions = [(None, path)]
    fora = set(ConfiguracioRepository.docents_fora(db))
    amb_horari: dict[str, date | None] = {}
    try:
        for des_de, path in versions:
            for nom in _noms(institucio, path) - fora:
                amb_horari.setdefault(nom, des_de)
    except (OSError, ET.ParseError):
        log.warning("L'horari d'avui o un de futur no es pot llegir", exc_info=True)
        return None
    return amb_horari


def docents_sense_dades(db: Session, institucio: str, sense_versions: Iterable[int] = ()) -> set[str]:
    """Els noms que no surten a cap registre ni a cap horari desat (fora de
    `sense_versions`), també els de la llista `docents_fora` mentre hi hagi algun
    horari. Si un dels horaris no es pot llegir, cap."""
    noms = ProfessorsRepository.sense_registres(db)
    fora = ConfiguracioRepository.docents_fora(db)
    if not noms and not fora:
        return set()
    horaris = docents_per_horari(db, institucio, sense_versions)
    if horaris is None:
        return set()
    if horaris:
        noms |= ProfessorsRepository.sense_registres(db, fora)
    return noms.difference(*(docents for _inici, docents in horaris))


def docents_nomes_a(db: Session, institucio: str, version_id: int) -> set[str]:
    """Els que només són a aquesta versió de l'horari."""
    altres = docents_per_horari(db, institucio, [version_id])
    versio = XMLVersionRepository.get(db, version_id)
    if altres is None or versio is None:
        return set()
    try:
        return _noms(institucio, versio.path).difference(*(docents for _inici, docents in altres))
    except (OSError, ET.ParseError):
        return set()  # l'horari que s'esborra no es pot llegir: no se'n sap res


def treu_docents_sense_dades(db: Session, institucio: str, nomes: Iterable[str] | None = None) -> list[str]:
    """Esborra els noms que ja no surten enlloc (o `nomes` aquests, si és el cas),
    també de `docents_fora`, i els retorna. No fa commit."""
    db.flush()
    noms = docents_sense_dades(db, institucio)
    if nomes is not None:
        noms &= set(nomes)
    if noms:
        ProfessorsRepository.esborra(db, noms)
        fora = ConfiguracioRepository.docents_fora(db)
        if noms & set(fora):
            queden = json.dumps([nom for nom in fora if nom not in noms], ensure_ascii=False)
            ConfiguracioRepository.desa(db, "docents_fora", queden, tipus="json")
    return sorted(noms, key=natural)
