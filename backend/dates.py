"""
Una data i les maneres de mostrar-la (en l'idioma actiu) que fan servir els PDF
i el motor.
"""

from datetime import date, datetime

from babel.dates import format_date

import i18n_setup

# Els dies de la setmana en català, per l'índex de date.weekday() (0 = dilluns): els noms
# canònics de l'XML de FET (horari.lector) i dels informes i les estadístiques.
DIES_SETMANA = ("Dilluns", "Dimarts", "Dimecres", "Dijous", "Divendres", "Dissabte", "Diumenge")
LABORABLES = DIES_SETMANA[:5]


def nom_dia_setmana(data: date | datetime) -> str:
    """El nom català del dia de la setmana d'una data («Dilluns»)."""
    return DIES_SETMANA[data.weekday()]


def data_completa(data: date | datetime) -> str:
    """Data amb el dia de la setmana, en l'idioma actiu i amb majúscula inicial."""
    text = format_date(data, format="full", locale=i18n_setup.idioma_actual())
    return text[:1].upper() + text[1:] if text else text


def data_compacta(data: date | datetime) -> str:
    """Data AAMMDD per als noms de fitxer dels PDF."""
    return data.strftime("%y%m%d")


def parse_date(date_str: date | str) -> date:
    """Converteix string YYYY-MM-DD a objecte date de Python"""
    if isinstance(date_str, date):
        return date_str
    return datetime.strptime(date_str, "%Y-%m-%d").date()
