"""El .fet que desa FET després de generar (`…_data_and_timetable.fet`), convertit a l'XML dels
professors que exporta FET mateix (`…_teachers.xml`): la resta del programa només coneix aquest.

Només val si totes les activitats actives tenen dia i hora fixats; si en falta cap, no es
converteix res. El .fet no es desa: porta més dades de les que calen."""

import xml.etree.ElementTree as ET
from collections.abc import Iterator
from dataclasses import dataclass

import defusedxml.ElementTree as SafeET  # type: ignore[import-untyped]
from defusedxml import DefusedXmlException  # type: ignore[import-untyped]

from errors_domini import NoValid

MAX_ACTIVITATS_A_L_AVIS = 20
# Caràcters de l'XML que en sortiria. Cada hora ocupada repeteix els grups i les aules per a cada
# professor: sense límit, un .fet de 60 KB ocuparia 670 MB de memòria. L'exemple més gran dels que
# porta FET (una universitat) en fa 14 milions; un centre, menys d'1,5. Amb 20, uns 200 MB.
MAX_MIDA = 20_000_000


@dataclass(frozen=True)
class _Activitat:
    id: str
    professors: list[str]
    assignatura: str
    etiquetes: list[str]
    grups: list[str]
    durada: int


def converteix(cami: str) -> None:
    """Substitueix el .fet de `cami` per l'XML dels professors equivalent."""
    try:
        arrel = SafeET.parse(cami).getroot()
        horari = _horari_de_professors(arrel)
    except (SafeET.ParseError, DefusedXmlException, LookupError, ValueError):
        # També una codificació desconeguda, una durada que no és un número o un professor que no és a la llista
        raise NoValid("El fitxer no és un .fet vàlid", codi="fet_no_valid") from None
    ET.indent(horari)
    ET.ElementTree(horari).write(cami, encoding="UTF-8", xml_declaration=True)


def _horari_de_professors(arrel: ET.Element) -> ET.Element:
    # En mode matí i tarda, Days_List ja són els mitjos dies, que és el que exporta FET
    dies = _noms(arrel, "Days_List//Name")
    hores = _noms(arrel, "Hours_List//Name")
    professors = _noms(arrel, "Teachers_List/Teacher/Name")
    if arrel.tag != "fet" or not dies or not hores or not professors:
        raise ValueError("Sense dies, hores o professors")

    activitats = [
        _Activitat(
            id=a.findtext("Id", ""),
            professors=_noms(a, "Teacher"),
            assignatura=a.findtext("Subject", ""),
            etiquetes=_noms(a, "Activity_Tag"),
            grups=_noms(a, "Students"),
            durada=int(a.findtext("Duration", "")),
        )
        for a in arrel.iterfind("Activities_List/Activity")
        if _activa(a)
    ]
    if not activitats:
        raise ValueError("Cap activitat activa")
    ids = {a.id for a in activitats}
    if "" in ids or len(ids) < len(activitats):
        raise ValueError("Activitats sense Id o amb un de repetit")  # no se sabria quina hora és de cada una
    inicis = _inicis(arrel, activitats, dies, hores)
    _comprova_que_no_en_falten(activitats, inicis)

    aules = _aules(arrel)
    mida = len(professors) * (_mida(dies) + len(dies) * _mida(hores)) + sum(
        a.durada
        * len(a.professors)
        * _mida([a.id, a.assignatura, *a.etiquetes, *a.grups, *(nom for _, nom in aules.get(a.id, []))])
        for a in activitats
    )
    if mida > MAX_MIDA:
        raise ValueError("L'XML seria massa gran")

    caselles: dict[str, dict[tuple[int, int], _Activitat]] = {professor: {} for professor in professors}
    for activitat in activitats:
        dia, inici = inicis[activitat.id]
        for hora in range(inici, inici + activitat.durada):
            for professor in activitat.professors:
                if caselles[professor].setdefault((dia, hora), activitat) is not activitat:
                    raise NoValid(
                        f"{professor} té dues activitats a la mateixa hora ({dies[dia]}, {hores[hora]}). "
                        "A FET, genera l'horari i torna'l a desar.",
                        codi="fet_dues_activitats",
                        params={"professor": professor, "dia": dies[dia], "hora": hores[hora]},
                    )

    horari = ET.Element("Teachers_Timetable")
    for professor, ocupades in caselles.items():
        element_professor = ET.SubElement(horari, "Teacher", name=professor)
        for dia, nom_dia in enumerate(dies):
            element_dia = ET.SubElement(element_professor, "Day", name=nom_dia)
            for hora, nom_hora in enumerate(hores):
                element_hora = ET.SubElement(element_dia, "Hour", name=nom_hora)
                if ocupada := ocupades.get((dia, hora)):
                    _escriu(element_hora, ocupada, aules.get(ocupada.id, []))
    return horari


def _noms(arrel: ET.Element, cami: str) -> list[str]:
    return [element.text or "" for element in arrel.iterfind(cami)]


def _mida(noms: list[str]) -> int:
    """Caràcters que ocupen a l'XML uns elements amb aquests noms (40: etiqueta, atribut i sagnat)."""
    return sum(len(nom) + 40 for nom in noms)


def _activa(element: ET.Element) -> bool:
    return element.findtext("Active", "true").strip() == "true"


def _restriccions(arrel: ET.Element, llista: str, tipus: str) -> Iterator[tuple[str, ET.Element]]:
    """(id de l'activitat, restricció) de les actives que s'han de complir sempre (pes 100)."""
    for restriccio in arrel.iterfind(f"{llista}/{tipus}"):
        if _activa(restriccio) and float(restriccio.findtext("Weight_Percentage", "")) == 100:
            yield restriccio.findtext("Activity_Id", ""), restriccio


def _inicis(
    arrel: ET.Element, activitats: list[_Activitat], dies: list[str], hores: list[str]
) -> dict[str, tuple[int, int]]:
    """On comença cada activitat: (índex del dia, índex de l'hora). Hi falten les que no tenen un sol
    lloc fixat, o que no hi caben (un dia o una hora que no existeix, o més enllà de l'última hora)."""
    llocs: dict[str, set[tuple[str, str]]] = {}
    for activitat, r in _restriccions(arrel, "Time_Constraints_List", "ConstraintActivityPreferredStartingTime"):
        # Preferred_Day i Preferred_Hour: com ho deien les versions antigues de FET
        dia = r.findtext("Day", r.findtext("Preferred_Day", ""))
        hora = r.findtext("Hour", r.findtext("Preferred_Hour", ""))
        llocs.setdefault(activitat, set()).add((dia, hora))
    # El primer índex de cada nom; un diccionari, perquè la llista d'hores pot ser molt llarga
    index_dia = {nom: i for i, nom in reversed(list(enumerate(dies)))}
    index_hora = {nom: i for i, nom in reversed(list(enumerate(hores)))}
    inicis = {}
    for a in activitats:
        fixats = llocs.get(a.id, set())
        if len(fixats) != 1:
            continue
        [(dia, hora)] = fixats
        if dia in index_dia and hora in index_hora and 1 <= a.durada <= len(hores) - index_hora[hora]:
            inicis[a.id] = (index_dia[dia], index_hora[hora])
    return inicis


def _comprova_que_no_en_falten(activitats: list[_Activitat], inicis: dict[str, tuple[int, int]]) -> None:
    falten = [a for a in activitats if a.id not in inicis]
    if not falten:
        return
    # Sense cap de fixada, l'horari encara no s'ha generat: la llista seria tot el centre
    llista = falten[:MAX_ACTIVITATS_A_L_AVIS] if inicis else []
    raise NoValid(
        f"En aquest fitxer hi ha activitats sense dia i hora ({len(falten)}). A FET, genera l'horari i tria el "
        "fitxer que acaba en _data_and_timetable.fet, o desactiva les que no calguin.",
        codi="fet_activitats_sense_hora",
        params={
            "n": len(falten),
            "activitats": [
                {"assignatura": a.assignatura, "professors": a.professors, "grups": a.grups} for a in llista
            ],
        },
    )


def _aules(arrel: ET.Element) -> dict[str, list[tuple[str, str]]]:
    """L'aula de cada activitat i, si és virtual, les de debò. La que assigna FET en generar va al
    final de la llista, després de les preferències de qui fa l'horari: mana l'última."""
    return {
        activitat: [("Room", r.findtext("Room", "")), *(("Real_Room", nom) for nom in _noms(r, "Real_Room"))]
        for activitat, r in _restriccions(arrel, "Space_Constraints_List", "ConstraintActivityPreferredRoom")
    }


def _escriu(hora: ET.Element, activitat: _Activitat, aules: list[tuple[str, str]]) -> None:
    ET.SubElement(hora, "Activity", id=activitat.id)
    elements = [
        ("Subject", activitat.assignatura),
        *(("Activity_Tag", nom) for nom in activitat.etiquetes),
        *(("Students", nom) for nom in activitat.grups),
        *aules,
    ]
    for etiqueta, nom in elements:
        ET.SubElement(hora, etiqueta, name=nom)
