"""
Utils per treballar amb grups i les seves abreviatures.

Aquest mòdul llegeix les abreviatures de grups configurades manualment
des de SQLite per institució i proporciona funcions per aplicar-les.
"""

import logging

from database import get_data_db_session
from grups.repositories import AbreviaturaGrupRepository
from horari.context import _get_institucio_actual as institucio_actual
from i18n_setup import _
from textos import amb_abreviatura

log = logging.getLogger(__name__)


# Memòria per centre: el planificador (aplicar_abreviatura_grup) n'aplica a molts grups seguits
_abreviatures_cache: dict[str, dict[str, str]] = {}


def _get_institucio_actual() -> str:
    """El centre de la petició en curs; fora, cal passar-lo explícitament."""

    return institucio_actual()


def carregar_abreviatures_grups(institucio: str | None = None) -> dict[str, str]:
    """
    Llegeix les abreviatures de grups des de SQLite de la institució actual.

    Returns:
        Diccionari amb abreviatures: {"ESO1A,ESO1B": "ESO1AB", ...}
        Retorna diccionari buit si no hi ha abreviatures; propaga els errors.
    """

    instit = institucio or _get_institucio_actual()
    with get_data_db_session(instit, lectura=True) as db:
        abreviatures_list = AbreviaturaGrupRepository.get_all(db)
        abreviatures = {a["grups_originals"]: a["abreviatura"] for a in abreviatures_list}
        log.debug(_("✅ Carregades {} abreviatures de grups des de BD").format(len(abreviatures)))
        return abreviatures


def get_abreviatures_cached(institucio: str | None = None) -> dict[str, str]:
    """
    Les abreviatures del centre, amb memòria (la buida grups.services quan canvien).

    Returns:
        Diccionari amb abreviatures cached
    """
    global _abreviatures_cache
    instit = institucio or _get_institucio_actual()

    if instit not in _abreviatures_cache:
        _abreviatures_cache[instit] = carregar_abreviatures_grups(instit)

    return _abreviatures_cache[instit]


def invalidar_cache_abreviatures(institucio: str | None = None):
    """
    Invalida el cache d'abreviatures: el d'un centre (quan en canvia les
    abreviatures) o, sense centre, el de tots (quan canvia el centre per
    defecte).
    """
    global _abreviatures_cache
    if institucio:
        _abreviatures_cache.pop(institucio, None)
    else:
        _abreviatures_cache = {}


def aplicar_abreviatura_grup(grup: str) -> str:
    """
    Aplica abreviatures també a un grup individual.

    Si el grup no és una combinació (sense comes) però forma part
    d'una abreviatura definida, retorna l'abreviatura.
    """
    if not grup:
        return grup

    abreviatures = get_abreviatures_cached()
    abreujat = amb_abreviatura(grup, abreviatures)
    if abreujat != grup:
        return abreujat

    for originals, abbr in abreviatures.items():
        parts = [g.strip() for g in originals.split(",") if g.strip()]
        if grup in parts:
            return abbr

    return grup
