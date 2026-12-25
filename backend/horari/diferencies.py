"""Què canvia d'un horari a un altre (en pujar un XML nou, respecte del que
substitueix). Es comparen els horaris llegits (GestorHorariWeb, amb la
configuració del centre: el que veuen les pantalles), no el text de l'XML:
FET hi canvia l'ordre i els ids sense que canviï res.

Una fila per canvi: un professor afegit o retirat (sense les seves
activitats), un dia o una hora afegits o trets (sense les activitats de
dins) i, per a la resta, cada activitat (dia, hora, professor) nova, treta o
canviada (assignatura, grup, aula)."""

import csv
import io
from collections import Counter
from dataclasses import dataclass

from horari.lector import GestorHorariWeb
from i18n_setup import translate as _
from noms import ordre_alfabetic
from textos import cella_csv

# Els tipus de canvi, en l'ordre dels recomptes
CANVIS = (
    "professor_afegit",
    "professor_retirat",
    "dia_afegit",
    "dia_tret",
    "hora_afegida",
    "hora_treta",
    "activitat_nova",
    "activitat_treta",
    "activitat_canviada",
)


@dataclass(frozen=True)
class Activitat:
    assignatura: str
    grup: str
    aula: str


@dataclass(frozen=True)
class Diferencia:
    dia: str  # buit en un professor afegit o retirat
    hora: str  # buit en un professor o un dia
    professor: str  # buit en un dia o una hora
    canvi: str  # un de CANVIS
    abans: Activitat | None = None
    despres: Activitat | None = None


def _activitat(horari: GestorHorariWeb, dia: str, hora: str, professor: str) -> Activitat | None:
    """L'activitat de l'horari; una hora sense res (ni assignatura, ni grup, ni aula) no n'és cap."""
    a = horari.horari.get(dia, {}).get(hora, {}).get(professor) or {}
    activitat = Activitat(a.get("assignatura", ""), a.get("grup", ""), a.get("aula", ""))
    return activitat if any((activitat.assignatura, activitat.grup, activitat.aula)) else None


def _ordre_dies(vell: GestorHorariWeb, nou: GestorHorariWeb) -> dict[str, int]:
    """Cada dia, pel dia de la setmana (la regla de get_dia_name); els que no
    se'n sap, al final en l'ordre de l'XML."""
    ordre: dict[str, int] = {}
    for horari in (nou, vell):
        for index in range(7):
            ordre.setdefault(horari.get_dia_name(index), index)
    for posicio, dia in enumerate([*nou.dies, *vell.dies]):
        ordre.setdefault(dia, 7 + posicio)
    return ordre


def diferencies(vell: GestorHorariWeb, nou: GestorHorariWeb) -> list[Diferencia]:
    """Totes les diferències de `vell` a `nou`, per dia de la setmana, hora en
    l'ordre de l'horari i professor (els professors i els dies, primer)."""
    files: list[Diferencia] = []
    professors_vells, professors_nous = set(vell.professors), set(nou.professors)
    files += [Diferencia("", "", p, "professor_afegit") for p in professors_nous - professors_vells]
    files += [Diferencia("", "", p, "professor_retirat") for p in professors_vells - professors_nous]
    files += [Diferencia(d, "", "", "dia_afegit") for d in set(nou.dies) - set(vell.dies)]
    files += [Diferencia(d, "", "", "dia_tret") for d in set(vell.dies) - set(nou.dies)]
    files += [Diferencia("", h, "", "hora_afegida") for h in set(nou.hores) - set(vell.hores)]
    files += [Diferencia("", h, "", "hora_treta") for h in set(vell.hores) - set(nou.hores)]

    dies = [d for d in nou.dies if d in set(vell.dies)]
    hores = [h for h in nou.hores if h in set(vell.hores)]
    for professor in professors_vells & professors_nous:
        for dia in dies:
            for hora in hores:
                abans, despres = _activitat(vell, dia, hora, professor), _activitat(nou, dia, hora, professor)
                if abans == despres:
                    continue
                canvi = (
                    "activitat_nova"
                    if abans is None
                    else "activitat_treta"
                    if despres is None
                    else "activitat_canviada"
                )
                files.append(Diferencia(dia, hora, professor, canvi, abans, despres))

    ordre_dia = _ordre_dies(vell, nou)
    ordre_hora = {h: i for i, h in enumerate(dict.fromkeys([*nou.hores, *vell.hores]))}
    return sorted(
        files,
        key=lambda f: (
            ordre_dia.get(f.dia, -1) if f.dia else -1,
            ordre_hora.get(f.hora, -1) if f.hora else -1,
            ordre_alfabetic(f.professor),
            CANVIS.index(f.canvi),
        ),
    )


def recomptes(files: list[Diferencia]) -> dict[str, int]:
    """Quantes n'hi ha de cada tipus, i el total."""
    compte = Counter(f.canvi for f in files)
    return {"total": len(files), **{canvi: compte[canvi] for canvi in CANVIS}}


def _text_canvi(canvi: str) -> str:
    return {
        "professor_afegit": _("Professor nou"),
        "professor_retirat": _("Professor retirat"),
        "dia_afegit": _("Dia nou"),
        "dia_tret": _("Dia tret"),
        "hora_afegida": _("Hora nova"),
        "hora_treta": _("Hora treta"),
        "activitat_nova": _("Activitat nova"),
        "activitat_treta": _("Activitat treta"),
        "activitat_canviada": _("Activitat canviada"),
    }[canvi]


def _text_activitat(activitat: Activitat | None) -> str:
    return " · ".join(t for t in (activitat.assignatura, activitat.grup, activitat.aula) if t) if activitat else ""


def com_a_csv(files: list[Diferencia]) -> str:
    """Totes les diferències en un CSV per a un full de càlcul: UTF-8 amb BOM
    (l'Excel l'obre bé), separador «;», capçaleres a l'idioma del centre."""
    sortida = io.StringIO()
    escriptor = csv.writer(sortida, delimiter=";", lineterminator="\r\n")
    escriptor.writerow([_("Dia"), _("Hora"), _("Professor"), _("Canvi"), _("Abans"), _("Després")])
    for f in files:
        escriptor.writerow(
            [
                cella_csv(f.dia),
                cella_csv(f.hora),
                cella_csv(f.professor),
                _text_canvi(f.canvi),
                cella_csv(_text_activitat(f.abans)),
                cella_csv(_text_activitat(f.despres)),
            ]
        )
    return "\ufeff" + sortida.getvalue()
