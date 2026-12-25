"""Si una activitat de les prioritats es pot fer servir per assignar vigilants."""

from config import constants
from prioritats.memoria import categoria_de_prioritat


def es_auto_assignable(tipus_activitat: str) -> bool:
    """Si un tipus d'activitat és assignable automàticament segons les
    categories configurades i les actives."""
    if not tipus_activitat:
        return False

    # Fallback defensiu si encara no s'han carregat categories des de BD.
    if not constants.ORDRE_PRIORITATS:
        return tipus_activitat == "alliberat" or tipus_activitat in constants.PRIORITATS

    categoria = categoria_de_prioritat(tipus_activitat)
    if categoria >= len(constants.ORDRE_PRIORITATS):
        return False

    return categoria >= len(constants.CATEGORIES_ACTIVES) or constants.CATEGORIES_ACTIVES[categoria]
