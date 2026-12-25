"""Icones dels avisos del PDF: els emojis del text es canvien per imatges
PNG (els visors de PDF no tenen els emojis)."""

from pathlib import Path

_CARPETA = Path(__file__).with_name("icones")
_ICONES = {"🕐": "clock.png", "🏫": "building.png", "⚠️": "warning.png", "❌": "error.png"}


def amb_icones(text: str) -> str:
    """El text amb cada emoji conegut canviat per la seva icona (etiqueta <img>
    d'un Paragraph de ReportLab)."""
    for emoji, fitxer in _ICONES.items():
        if emoji in text:
            text = text.replace(emoji, f'<img src="{_CARPETA / fitxer}" width="12" height="12" valign="middle"/>')
    return text


# Els emojis que diuen de quin tipus és un avís: qui en porta un no porta la icona de la gravetat
_DE_TIPUS = ("🏫", "🕐", "🔄", "ℹ️", "•")


def amb_gravetat(avis: str, important: bool) -> str:
    """L'avís amb l'emoji de la seva gravetat al davant (❌ important, ⚠️ avís), si
    no en porta cap de tipus: el text de l'avís no el du (a la pantalla, la
    gravetat ja té la seva icona) i al PDF el canvia per una icona amb_icones."""
    return avis if avis.startswith(_DE_TIPUS) else f"{'❌' if important else '⚠️'} {avis}"
