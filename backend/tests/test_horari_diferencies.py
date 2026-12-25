"""Què canvia d'un horari a un altre (horari/diferencies.py), amb l'XML
d'exemple i una còpia retocada (cap XML real)."""

import copy
import xml.etree.ElementTree as ET
from pathlib import Path

from horari.diferencies import Activitat, Diferencia, com_a_csv, diferencies, recomptes
from horari.lector import GestorHorariWeb

EXEMPLE = Path(__file__).resolve().parents[2] / "data" / "exemple" / "teachers.xml"


def _hora(arrel, professor, dia, hora):
    teacher = next(t for t in arrel.findall("Teacher") if t.get("name") == professor)
    day = next(d for d in teacher.findall("Day") if d.get("name") == dia)
    return next(h for h in day.findall("Hour") if h.get("name") == hora)


def _retocat(tmp_path, retoc) -> GestorHorariWeb:
    arbre = ET.parse(EXEMPLE)
    retoc(arbre.getroot())
    cami = tmp_path / "retocat.xml"
    arbre.write(cami, encoding="utf-8")
    return GestorHorariWeb(str(cami))


def test_el_mateix_horari_no_te_cap_diferencia():
    assert diferencies(GestorHorariWeb(str(EXEMPLE)), GestorHorariWeb(str(EXEMPLE))) == []


def test_activitats_noves_tretes_i_canviades_i_professors(tmp_path):
    def retoc(arrel):
        _hora(arrel, "Prof 1", "Dilluns", "09:00").find("Subject").set("name", "Mates")  # canviada
        hora = _hora(arrel, "Prof 1", "Dilluns", "10:00")  # treta
        for fill in list(hora):
            hora.remove(fill)
        ET.SubElement(_hora(arrel, "Prof 1", "Dilluns", "08:00"), "Subject", name="Guàrdia")  # nova
        retirat = next(t for t in arrel.findall("Teacher") if t.get("name") == "Prof 2")
        arrel.remove(retirat)
        nou = copy.deepcopy(retirat)
        nou.set("name", "Prof 99")
        arrel.append(nou)

    vell = GestorHorariWeb(str(EXEMPLE))
    files = diferencies(vell, _retocat(tmp_path, retoc))
    assert files == [
        Diferencia("", "", "Prof 2", "professor_retirat"),
        Diferencia("", "", "Prof 99", "professor_afegit"),
        Diferencia("Dilluns", "08:00", "Prof 1", "activitat_nova", None, Activitat("Guàrdia", "", "")),
        Diferencia(
            "Dilluns",
            "09:00",
            "Prof 1",
            "activitat_canviada",
            Activitat("E.F.", "3-ESO-A", ""),
            Activitat("Mates", "3-ESO-A", ""),
        ),
        Diferencia("Dilluns", "10:00", "Prof 1", "activitat_treta", Activitat("E.F.", "3-ESO-C", ""), None),
    ]
    assert recomptes(files) == {
        "total": 5,
        "professor_afegit": 1,
        "professor_retirat": 1,
        "dia_afegit": 0,
        "dia_tret": 0,
        "hora_afegida": 0,
        "hora_treta": 0,
        "activitat_nova": 1,
        "activitat_treta": 1,
        "activitat_canviada": 1,
    }


def test_un_dia_o_una_hora_que_falten_son_una_fila_sense_les_activitats(tmp_path):
    def retoc(arrel):
        for teacher in arrel.findall("Teacher"):
            for day in teacher.findall("Day"):
                if day.get("name") == "Divendres":
                    teacher.remove(day)
                    continue
                for hour in day.findall("Hour"):
                    if hour.get("name") == "PATI":
                        hour.set("name", "ESBARJO")

    files = diferencies(GestorHorariWeb(str(EXEMPLE)), _retocat(tmp_path, retoc))
    assert files == [
        Diferencia("", "ESBARJO", "", "hora_afegida"),
        Diferencia("", "PATI", "", "hora_treta"),
        Diferencia("Divendres", "", "", "dia_tret"),
    ]


def test_el_csv_porta_bom_separador_i_totes_les_files():
    files = [
        Diferencia("", "", "Prof 2", "professor_retirat"),
        Diferencia(
            "Dilluns",
            "09:00",
            "Prof 1",
            "activitat_canviada",
            Activitat("E.F.", "3-ESO-A", ""),
            Activitat("Mates", "3-ESO-A", "A1"),
        ),
    ]
    text = com_a_csv(files)
    assert text.startswith("\ufeff")
    assert text[1:].split("\r\n") == [
        "Dia;Hora;Professor;Canvi;Abans;Després",
        ";;Prof 2;Professor retirat;;",
        "Dilluns;09:00;Prof 1;Activitat canviada;E.F. · 3-ESO-A;Mates · 3-ESO-A · A1",
        "",
    ]


def test_el_csv_no_deixa_cap_camp_de_l_xml_com_a_formula():
    # Codex (revisió 5, I1.5): un full de càlcul interpreta «=», «+», «-», «@», el
    # tabulador i el retorn al començament d'una cel·la com una fórmula
    files = [
        Diferencia("=1+1", "+09:00", "@Prof", "activitat_nova", None, Activitat("-Mates", "1A", "")),
        Diferencia("Dilluns", "\t09:00", "Prof 1", "activitat_treta", Activitat("Mates", "-1A", "")),
    ]
    assert com_a_csv(files)[1:].split("\r\n")[1:3] == [
        "'=1+1;'+09:00;'@Prof;Activitat nova;;'-Mates · 1A",
        "Dilluns;'\t09:00;Prof 1;Activitat treta;Mates · -1A;",
    ]
