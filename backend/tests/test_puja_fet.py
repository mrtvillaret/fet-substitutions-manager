"""Pujar el .fet amb l'horari fet és el mateix que pujar l'XML dels professors que exporta FET.

`dades_fet/` són els dos fitxers que ha escrit FET 7.12.0 (fet-cl) a partir d'un centre inventat:
activitats de més d'una hora (una fins a l'última del dia), amb dos professors, sense professor, sense
grups i desactivada; subgrup i curs sencer; aula virtual i aula triada per FET entre preferències; un
professor sense cap activitat, i restriccions d'hora desactivades o que no són obligatòries."""

import xml.etree.ElementTree as ET
from datetime import timedelta
from pathlib import Path

import pytest
from test_files_api import AVUI, XML, _fitxers, _limiter_net, _puja, _versions, centre, client  # noqa: F401

from database import get_data_dir_for_institucio
from errors_domini import NoValid
from horari import fet
from horari.lector import GestorHorariWeb

DADES = Path(__file__).parent / "dades_fet"
FET = (DADES / "centre.fet").read_text(encoding="utf-8-sig")
OFICIAL = (DADES / "centre_teachers.xml").read_text(encoding="utf-8-sig")


def _converteix(tmp_path, text):
    fitxer = tmp_path / "horari.xml"
    fitxer.write_text(text, encoding="utf-8")
    fet.converteix(str(fitxer))
    return fitxer


def _arbre(element):
    return element.tag, element.attrib, [_arbre(fill) for fill in element]


def _restriccio(activitat, dia, hora, pes=100, activa="true", prefix=""):
    return (
        f"<ConstraintActivityPreferredStartingTime><Weight_Percentage>{pes}</Weight_Percentage>"
        f"<Activity_Id>{activitat}</Activity_Id><{prefix}Day>{dia}</{prefix}Day><{prefix}Hour>{hora}</{prefix}Hour>"
        f"<Active>{activa}</Active></ConstraintActivityPreferredStartingTime>"
    )


def _amb(*restriccions, sense=()):
    """El .fet del centre inventat, sense l'hora fixada d'unes activitats i amb unes restriccions de més."""
    arrel = ET.fromstring(FET.encode())
    llista = arrel.find("Time_Constraints_List")
    for r in llista.findall("ConstraintActivityPreferredStartingTime"):
        if r.findtext("Activity_Id") in sense:
            llista.remove(r)
    llista.extend(ET.fromstring(r) for r in restriccions)
    return ET.tostring(arrel, encoding="unicode")


def test_el_mateix_que_exporta_fet(tmp_path):
    assert _arbre(ET.parse(_converteix(tmp_path, FET)).getroot()) == _arbre(ET.fromstring(OFICIAL.encode()))


def test_les_versions_antigues_diuen_preferred_day(tmp_path):
    antic = _converteix(tmp_path, _amb(_restriccio(4, "Dijous", "09:00", prefix="Preferred_"), sense={"4"}))
    assert _arbre(ET.parse(antic).getroot()) == _arbre(ET.fromstring(OFICIAL.encode()))


def test_l_horari_d_exemple_fa_l_anada_i_la_tornada(tmp_path):
    """L'XML d'exemple escrit com un .fet (cada hora d'una activitat, una activitat) torna igual, casella per casella."""
    original = ET.fromstring(XML)
    activitats: dict[tuple, tuple[list, ET.Element]] = {}
    for professor in original:
        for dia in professor:
            for hora in dia:
                if len(hora):
                    contingut = tuple((e.tag, e.get("name")) for e in hora if e.tag != "Activity")
                    clau = (hora.find("Activity").get("id"), dia.get("name"), hora.get("name"), contingut)
                    activitats.setdefault(clau, ([], hora))[0].append(professor.get("name"))
    arrel = ET.Element("fet")

    def afegeix(pare, etiqueta, *fills):
        element = ET.SubElement(pare, etiqueta)
        for nom, text in fills:
            ET.SubElement(element, nom).text = text
        return element

    for llista, etiqueta, noms in (
        ("Days_List", "Day", [d.get("name") for d in original[0]]),
        ("Hours_List", "Hour", [h.get("name") for h in original[0][0]]),
        ("Teachers_List", "Teacher", [p.get("name") for p in original]),
    ):
        element = ET.SubElement(arrel, llista)
        for nom in noms:
            afegeix(element, etiqueta, ("Name", nom))
    pares = [ET.SubElement(arrel, n) for n in ("Activities_List", "Time_Constraints_List", "Space_Constraints_List")]
    for i, ((_id, dia, hora, _contingut), (professors, element)) in enumerate(activitats.items()):
        noms = [("Teacher", p) for p in professors]
        noms += [(e.tag, e.get("name")) for e in element if e.tag in ("Subject", "Activity_Tag", "Students")]
        afegeix(pares[0], "Activity", *noms, ("Duration", "1"), ("Id", str(i)), ("Active", "true"))
        fixada = (("Weight_Percentage", "100"), ("Activity_Id", str(i)))
        afegeix(pares[1], "ConstraintActivityPreferredStartingTime", *fixada, ("Day", dia), ("Hour", hora))
        for aula in element.findall("Room"):
            afegeix(pares[2], "ConstraintActivityPreferredRoom", *fixada, ("Room", aula.get("name")))
    tornat = GestorHorariWeb(str(_converteix(tmp_path, ET.tostring(arrel, encoding="unicode"))))

    exemple = tmp_path / "exemple.xml"
    exemple.write_bytes(XML)
    esperat = GestorHorariWeb(str(exemple))
    assert len(activitats) > 500
    assert (tornat.professors, tornat.dies, tornat.hores) == (esperat.professors, esperat.dies, esperat.hores)
    assert tornat.horari == esperat.horari


SOCIALS = {"assignatura": "Socials", "professors": ["Prof 3"], "grups": ["1-ESO"]}
ESTUDI = {"assignatura": "Estudi", "professors": [], "grups": ["1-ESO-B"]}


@pytest.mark.parametrize(
    ("text", "n", "llista"),
    [
        (_amb(sense={"5"}), 1, [SOCIALS]),
        (_amb(sense={"6"}), 1, [ESTUDI]),  # tampoc sense professor
        (_amb(sense={"5", "6"}), 2, [SOCIALS, ESTUDI]),
        (_amb(_restriccio(5, "Dimarts", "08:00", pes=99.9), sense={"5"}), 1, [SOCIALS]),
        (_amb(_restriccio(5, "Dimarts", "08:00", activa="false"), sense={"5"}), 1, [SOCIALS]),
        (_amb(_restriccio(5, "Dimarts", "12:00"), sense={"5"}), 1, [SOCIALS]),  # una hora que no existeix
        (_amb(_restriccio(5, "Dimarts", "PATI"), sense={"5"}), 1, [SOCIALS]),  # dura tres hores i en queden dues
        (_amb(_restriccio(5, "Dilluns", "08:00")), 1, [SOCIALS]),  # fixada a dos llocs
        (_amb(sense={"1", "2", "3", "4", "5", "6", "8"}), 7, []),  # cap de fixada: encara no s'ha generat
    ],
)
def test_si_falta_una_activitat_no_es_puja_res(client, centre, text, n, llista):
    resposta = _puja(client, nom="centre.fet", contingut=text.encode(), confirma="true")
    assert resposta.status_code == 400
    assert resposta.json()["codi"] == "fet_activitats_sense_hora"
    assert resposta.json()["params"] == {"n": n, "activitats": llista}
    assert (_versions(centre), _fitxers(centre)) == ([], [])


def test_la_llista_te_un_maxim(tmp_path):
    activitat = "<Activity><Subject>Reunió</Subject><Duration>1</Duration><Id>{}</Id></Activity>"
    text = FET.replace(
        "</Activities_List>", "".join(activitat.format(i) for i in range(100, 130)) + "</Activities_List>"
    )
    with pytest.raises(NoValid) as error:
        _converteix(tmp_path, text)
    assert (error.value.params["n"], len(error.value.params["activitats"])) == (30, 20)


@pytest.mark.parametrize(
    ("text", "codi"),
    [
        ("això no és cap XML", "fet_no_valid"),
        (OFICIAL, "fet_no_valid"),  # l'XML dels professors, amb l'extensió canviada
        ("<fet/>", "fet_no_valid"),
        ('<!DOCTYPE fet [<!ENTITY a "b">]><fet>&a;</fet>', "fet_no_valid"),
        (FET.replace("<Duration>3</Duration>", "<Duration>tres</Duration>"), "fet_no_valid"),
        (FET.replace("<Teacher>Prof 3</Teacher>", "<Teacher>Prof 9</Teacher>"), "fet_no_valid"),
        (FET.replace("<Active>true</Active>", "<Active>false</Active>"), "fet_no_valid"),  # cap activitat activa
        (FET.replace("<Id>5</Id>", "<Id>4</Id>"), "fet_no_valid"),  # un Id repetit
        (FET.replace("<Id>5</Id>", "<Id></Id>"), "fet_no_valid"),
        # Un XML massa gran: per la graella i pel que es repeteix a cada hora ocupada
        (FET.replace("</Hours_List>", "<Hour><Name>x</Name></Hour>" * 30_000 + "</Hours_List>"), "fet_no_valid"),
        (FET.replace("<Students>1-ESO</Students>", "<Students>1-ESO</Students>" * 200_000), "fet_no_valid"),
        (_amb(_restriccio(4, "Dimarts", "10:00"), sense={"4"}), "fet_dues_activitats"),
    ],
)
def test_un_fet_que_no_val_es_rebutja_sense_desar_res(client, centre, text, codi):
    resposta = _puja(client, nom="centre.fet", contingut=text.encode())
    assert (resposta.status_code, resposta.json()["codi"]) == (400, codi)
    assert (_versions(centre), _fitxers(centre)) == ([], [])


def test_puja_el_fet_i_a_l_historic_hi_queda_nomes_l_xml(client, centre):
    resposta = _puja(client, nom="centre_data_and_timetable.fet", contingut=FET.encode())
    assert resposta.status_code == 200, resposta.text
    dema = (AVUI + timedelta(days=1)).isoformat()
    repetida = _puja(client, nom="centre.fet", contingut=FET.encode(), data_inici=dema)
    assert repetida.json()["resultat"] == "identic_actual"
    carpeta = get_data_dir_for_institucio(centre)
    assert len(_versions(centre)) == 1
    [desat] = [p for p in carpeta.rglob("*") if p.suffix in (".xml", ".fet")]
    assert _arbre(ET.parse(desat).getroot()) == _arbre(ET.fromstring(OFICIAL.encode()))
