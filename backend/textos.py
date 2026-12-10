"""Normalització pura de noms i hores, compartida amb el motor sense adaptadors web."""

from functools import lru_cache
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
