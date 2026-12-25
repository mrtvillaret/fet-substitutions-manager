"""
Planificador (planificador/motor/disponibilitat.py): un professor que un
dia no té cap activitat «no treballa aquell dia», encara que el dia surti a
l'XML amb les franges buides (FET hi posa tots els dies). Amb horari
estricte, aquell dia queda bloquejat per als seus exàmens.
"""

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from planificador.compartit.franja import franja
from planificador.compartit.horaris_xml import horaris_professors
from planificador.compartit.normalitzacio import normalitzar_dia
from planificador.motor.avaluador import causa_dura
from planificador.motor.compatibilitat import DIAGNOSTIC
from planificador.motor.disponibilitat import analitzar_disponibilitat_sessio

HORES = ["09:00", "10:00", "11:30"]
# Com ho llegeix el planificador de l'XML: el dimarts hi és, però buit
HORARIS = {
    "Prof X": {
        normalitzar_dia("Dilluns"): {"09:00": {"assignatura": "Mat", "grup": "1-ESO-A"}},
        normalitzar_dia("Dimarts"): {},
    }
}
SESSIO = {"nom": "Mat 1r", "examens": [{"titular": "Prof X"}]}


def _analisi(dia, normalitzat):
    kw = {"horaris_professors_norm": HORARIS} if normalitzat else {}
    return analitzar_disponibilitat_sessio(SESSIO, dia, "10:00", HORARIS, HORES, ["1-ESO"], 1, **kw)


@pytest.mark.parametrize("normalitzat", [False, True])
def test_un_dia_sense_cap_activitat_es_no_treballa(normalitzat):
    analisi = _analisi("Dimarts", normalitzat)
    assert [i["professor"] for i in analisi["no_treballa_dia"]] == ["Prof X"]
    assert analisi["lliures"] == []


@pytest.mark.parametrize("normalitzat", [False, True])
def test_un_dia_amb_activitat_no_es_no_treballa(normalitzat):
    assert _analisi("Dilluns", normalitzat)["no_treballa_dia"] == []


def test_amb_horari_estricte_el_dia_lliure_queda_bloquejat():
    restriccions = {"restriccions_dures": {"professors_horari_estricte": ["Prof X"]}}
    # Prefix «1-ESO» (no és una data), com abans; comprovació dura de l'horari estricte
    ubicacio = franja("1-ESO_10:00")
    ubicacio = type(ubicacio)(ubicacio.clau, ubicacio.prefix, "Dimarts", None, ubicacio.hora)
    violacio = causa_dura(
        SESSIO,
        ubicacio,
        None,
        analisi=_analisi("Dimarts", True),
        politiques=DIAGNOSTIC,
        restriccions=restriccions,
    )
    assert violacio is not None and violacio.clau == "professors_estrictes"


@pytest.mark.parametrize(
    "dies",
    [
        ("Lunes", "Martes", "Miércoles", "Jueves", "Viernes"),
        ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday"),
        ("Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi"),
        ("Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì"),
        # «Martes» també és castellà: abans només es reconeixia aquest
        ("Luns", "Martes", "Mércores", "Xoves", "Venres"),
        ("Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira", "Sexta-feira"),
        # Cap nom reconegut: per ordre, com a la resta del programa
        ("Dia 1", "Dia 2", "Dia 3", "Dia 4", "Dia 5"),
        ("Lun", "Mar", "Mié", "Jue", "Vie"),
    ],
    ids=["es", "en", "fr", "it", "gl", "pt", "per_ordre", "abreviatures"],
)
def test_l_horari_es_el_mateix_amb_els_dies_en_qualsevol_idioma(dies):
    """En italià i en francès, el planificador creia que ningú no treballava cap dia."""
    arrel = ET.parse(Path(__file__).resolve().parents[2] / "data" / "exemple" / "teachers.xml").getroot()
    esperat = horaris_professors(arrel)
    noms = dict(zip(("Dilluns", "Dimarts", "Dimecres", "Dijous", "Divendres"), dies, strict=True))
    for dia in arrel.iter("Day"):
        dia.set("name", noms[dia.get("name")])
    assert horaris_professors(arrel) == esperat
