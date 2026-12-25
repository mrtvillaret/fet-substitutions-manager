"""Un XML ben format no és necessàriament un horari que el lector entengui."""

import pytest
from test_files_api import _fitxers, _limiter_net, _puja, _versions, _xml_actual, centre, client  # noqa: F401

from configuracio.repositories import ConfiguracioRepository
from database import get_data_db_session

TEXTOS = {
    "ca": "L'XML d'horari ha de contenir almenys un professor, un dia i una hora",
    "es": "El XML de horario debe contener al menos un profesor, un día y una hora",
    "en": "The timetable XML must contain at least one teacher, one day and one hour",
    "it": "L'XML dell'orario deve contenere almeno un docente, un giorno e un'ora",
}


@pytest.mark.parametrize(
    "xml",
    [
        b"<Teachers_Timetable/>",  # una arrel que no és de FET: test_files_api (xml_estructura_no_valida)
        b'<Teachers_Timetable><Teacher name="Prof prova"/></Teachers_Timetable>',
        b'<Teachers_Timetable><Teacher name="Prof prova"><Day name="Dilluns"/></Teacher></Teachers_Timetable>',
        b'<Teachers_Timetable><Teacher name=" "><Day name="Dilluns"><Hour name="09:00"/></Day></Teacher></Teachers_Timetable>',
    ],
)
@pytest.mark.parametrize("idioma", TEXTOS)
def test_xml_sense_estructura_es_rebutja_sense_desar_cap_versio(client, centre, idioma, xml):
    with get_data_db_session(centre) as db:
        ConfiguracioRepository.set(db, "idioma", idioma)
        db.commit()
    resposta = _puja(client, contingut=xml)
    assert resposta.status_code == 400, resposta.text
    assert resposta.json()["detail"] == TEXTOS[idioma]
    assert _versions(centre) == []
    assert _xml_actual(centre) is None
    assert _fitxers(centre) == []


def test_un_xml_invalid_no_substitueix_el_vigent(client, centre):
    assert _puja(client).status_code == 200  # l'XML d'exemple complet
    abans = _versions(centre), _xml_actual(centre), _fitxers(centre)
    assert _puja(client, contingut=b"<document/>", data_inici="2027-09-01").status_code == 400
    assert (_versions(centre), _xml_actual(centre), _fitxers(centre)) == abans


def _xml_dies(*dies):
    """Un professor amb una classe cada dia; l'hora, diferent per dia (com un horari de matí i tarda)."""
    cos = "".join(
        f'<Day name="{dia}"><Hour name="{8 + i:02d}:00"><Activity id="{i}" /><Subject name="A" />'
        f'<Students name="1-ESO-A" /></Hour></Day>'
        for i, dia in enumerate(dies)
    )
    return f'<Teachers_Timetable><Teacher name="Prof prova">{cos}</Teacher></Teachers_Timetable>'.encode()


LABORABLES = ("Dilluns", "Dimarts", "Dimecres", "Dijous", "Divendres")


@pytest.mark.parametrize(
    ("dies", "codi", "params", "es_pot_confirmar"),
    [
        # Els cinc laborables (també amb el cap de setmana, o un dia repetit amb el mateix nom, que s'ajunta): sense avís
        (LABORABLES, None, None, None),
        ((*LABORABLES, "Dissabte"), None, None, None),
        ((*LABORABLES, "Dilluns"), None, None, None),
        # Hi falten laborables: es pregunta
        (("Dilluns", "Dimarts", "Dijous"), "xml_dies_que_falten", {"dies": "wednesday,friday"}, True),
        # Algun nom no es reconeix, i els altres sí: es pregunta, dient quins
        (
            ("Dilluns", "Dimarts", "Dia 3", "Dijous", "Divendres"),
            "xml_dies_desconeguts",
            {"noms": "Dia 3", "seguents": [{"codi": "xml_dies_que_falten", "params": {"dies": "wednesday"}}]},
            True,
        ),
        # Cap nom reconegut: es pregunta (es llegiran per ordre)
        (("Dia 1", "Dia 2", "Dia 3", "Dia 4", "Dia 5"), "xml_dies_per_ordre", {}, True),
        # No s'admet, ni confirmant-ho: dos noms per al mateix dia, o més de set per ordre
        ((*LABORABLES, "Lunes"), "xml_dies_repetits", {"dies": "monday"}, False),
        (tuple(f"Dia {i}" for i in range(1, 9)), "xml_massa_dies", {}, False),
    ],
    ids=[
        "complet",
        "amb_dissabte",
        "mateix_nom_dues_vegades",
        "falten",
        "desconeguts",
        "per_ordre",
        "repetits",
        "massa_dies",
    ],
)
def test_els_dies_de_l_xml_es_revisen_abans_de_desar_lo(client, centre, dies, codi, params, es_pot_confirmar):
    resposta = _puja(client, contingut=_xml_dies(*dies))
    if codi is None:
        assert resposta.status_code == 200, resposta.text
        return
    assert (resposta.status_code, resposta.json()["codi"], resposta.json()["params"]) == (400, codi, params)
    assert (_versions(centre), _xml_actual(centre), _fitxers(centre)) == ([], None, [])  # no s'ha desat res
    confirmada = _puja(client, contingut=_xml_dies(*dies), confirma="true")
    assert confirmada.status_code == (200 if es_pot_confirmar else 400), confirmada.text
