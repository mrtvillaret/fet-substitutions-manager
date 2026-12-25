"""Lectura de l'horari dels professors des de l'XML de FET."""

from collections.abc import Collection

from planificador.compartit.dates import DIES_CAT
from planificador.compartit.normalitzacio import normalitzar_dia
from textos import index_dia, nom_net, normalitzar_hora


def _dies_de_l_xml(root) -> dict[str, str]:
    """El dia normalitzat de cada nom de dia de l'XML: pel nom o, si no se'n
    reconeix cap, per ordre (com GestorHorariWeb.get_dia_name)."""
    noms = list(dict.fromkeys(day.get("name") for day in root.iter("Day")))
    if any(index_dia(nom) is not None for nom in noms):
        return {nom: normalitzar_dia(nom) for nom in noms}
    # Pujar-ne un de més de set dies sense reconèixer no s'admet
    return {nom: normalitzar_dia(dia) for nom, dia in zip(noms, DIES_CAT, strict=False)}


def horaris_professors(root, docents_fora: Collection[str] = (), normalitza_hores: bool = False) -> dict:
    """{professor: {dia: {hora: {'assignatura', 'grup'}}}} de les hores amb
    classe o activitat, en l'ordre de l'XML, sense els `docents_fora` (els
    que no surten al gestor, a Configuració)."""
    horaris: dict = {}
    dies = _dies_de_l_xml(root)
    for teacher in root.findall("Teacher"):
        nom = nom_net(teacher.get("name"))
        if nom in docents_fora:
            continue
        horaris[nom] = {}
        for day in teacher.findall("Day"):
            dia = dies.get(day.get("name"), day.get("name"))
            horaris[nom][dia] = {}
            for hour in day.findall("Hour"):
                hora = normalitzar_hora(hour.get("name")) if normalitza_hores else hour.get("name")
                sub = hour.find("Subject")
                act = hour.find("Activity")
                if (act is not None and act.get("id")) or sub is not None:
                    students = hour.find("Students")
                    horaris[nom][dia][hora] = {
                        "assignatura": nom_net(sub.get("name")) if sub is not None else "",
                        "grup": students.get("name") if students is not None else "",
                    }
    return horaris
