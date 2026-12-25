"""Normalització pura de noms i hores, compartida amb el motor sense adaptadors web."""

import json
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import overload


@overload
def nom_net(valor: str) -> str: ...
@overload
def nom_net(valor: None) -> None: ...
def nom_net(valor: str | None) -> str | None:
    """El nom sense espais al principi ni al final (None continua sent None)."""
    if valor is None:
        return None
    return valor.strip()


@lru_cache(maxsize=256)
def normalitzar_hora(hora: str) -> str:
    """Normalitza una hora a format HH:MM amb zero padding."""
    if not hora or ":" not in hora:
        return hora
    parts = hora.split(":")
    if len(parts) < 2:
        return hora
    try:
        return f"{int(parts[0]):02d}:{int(parts[1]):02d}"
    except (ValueError, TypeError):
        return hora


# Els noms que es reconeixen per a cada dia de la setmana (0 = dilluns), sense accents ni
# majúscules: l'XML de FET només porta el nom del dia, no quin és. El fa scripts.genera_dies.
FITXER_DIES = Path(__file__).with_name("dies_setmana.json")


@lru_cache(maxsize=1)
def _index_dels_dies() -> dict[str, int]:
    dies = json.loads(FITXER_DIES.read_text(encoding="utf-8"))
    return {nom: index for index, noms in enumerate(dies) for nom in noms}


def nom_dia_normalitzat(nom: str) -> str:
    sense_accents = unicodedata.normalize("NFKD", nom.casefold())
    return "".join(c for c in sense_accents if not unicodedata.combining(c)).strip()


def index_dia(nom: str) -> int | None:
    """Quin dia de la setmana és un nom de dia de l'XML (0 = dilluns); None, si no es reconeix."""
    return _index_dels_dies().get(nom_dia_normalitzat(nom))


def ordre_de_les_hores(hores: list[str]):
    """Clau per ordenar hores: les de `hores` (les de l'horari del dia) en el
    seu ordre i, al final, les que no hi són (p. ex. d'una franja que un XML
    nou ha tret), per text. L'ordre de la pantalla de Vigilàncies i dels PDF."""
    posicio = {hora: i for i, hora in enumerate(hores)}
    return lambda hora: (posicio.get(hora, len(posicio)), hora)


def normalitzar_llista_grups(grups: str) -> str:
    """Una llista de grups separats per comes, sense espais i en ordre:
    «1-ESO-B, 1-ESO-A» i «1-ESO-A,1-ESO-B» són el mateix."""
    if not grups or "," not in grups:
        return grups.strip()
    return ",".join(sorted(g.strip() for g in grups.split(",")))


def amb_abreviatura(grups: str, abreviatures: dict[str, str]) -> str:
    """La llista de grups normalitzada, o la seva abreviatura si en té
    (`abreviatures`: {llista normalitzada: abreviatura}, de la configuració del centre)."""
    if not grups:
        return grups
    normalitzat = normalitzar_llista_grups(grups)
    return abreviatures.get(normalitzat, normalitzat)


# Cel·les de CSV: un full de càlcul llegeix com a fórmula una cel·la que comença per un d'aquests
# caràcters (també els d'amplada completa i el salt de línia); l'apòstrof del davant ho evita i
# en reimportar el fitxer es treu.
PREFIXOS_DE_FORMULA = ("=", "+", "-", "@", "\t", "\r", "\n", "＝", "＋", "－", "＠")


def cella_csv(text: str) -> str:
    return f"'{text}" if text.startswith(PREFIXOS_DE_FORMULA) else text


def valor_de_cella_csv(text: str) -> str:
    """El valor d'una cel·la escrita amb cella_csv (sense l'apòstrof que s'hi va afegir)."""
    return text[1:] if text.startswith("'") and text[1:].startswith(PREFIXOS_DE_FORMULA) else text
