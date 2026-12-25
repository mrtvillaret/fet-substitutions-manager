"""
Tests de la pujada de l'horari XML (horari/router.py, upload-xml): versionat,
i que el nom que envia el navegador no permet escriure fora de la carpeta de
la institució ni trepitjar l'XML vigent abans de desar-lo a l'històric.
"""

from datetime import timedelta

import pytest
from suport_api import (
    XML_EXEMPLE,
    client_per,
    crea_app,
    crea_usuari,
    entra,
    nova_institucio,
)
from suport_noms import unic
from suport_rellotge import AVUI

from configuracio.repositories import ConfiguracioRepository
from database import DATA_BASE_DIR, get_data_db_session, get_data_dir_for_institucio
from horari import router as horari
from horari.repositories import XMLVersionRepository
from models import Professor, Substitucio
from prioritats import router as prioritats
from rate_limit import limiter

APP = crea_app(horari.router, horari.router_admin, prioritats.router)
URL = "/api/files/upload-xml"
XML = XML_EXEMPLE.read_bytes()


@pytest.fixture(autouse=True)
def _limiter_net():
    limiter.reset()
    yield


def _usuari_de(institucio):
    nom = f"admin_{unic()}"
    crea_usuari(nom, institucio, "admin")
    return entra(client_per(APP), nom)


@pytest.fixture
def centre():
    return nova_institucio()


@pytest.fixture
def client(centre):
    return _usuari_de(centre)


def _puja(client, nom="horari.xml", contingut=XML, **form):
    return client.post(URL, files={"file": (nom, contingut, "text/xml")}, data=form)


def _xml_actual(centre):
    with get_data_db_session(centre) as db:
        return ConfiguracioRepository.get(db, "xml_horari_path")


def _versions(centre):
    with get_data_db_session(centre) as db:
        return [{"path": v.path, "data_inici": v.data_inici} for v in XMLVersionRepository.list_all(db)]


def _fitxers(centre):
    carpeta = get_data_dir_for_institucio(centre)
    return sorted(str(p.relative_to(carpeta)) for p in carpeta.rglob("*.xml"))


# ---------------------------------------------------- fitxers que s'accepten


def test_nomes_s_accepten_fitxers_xml(client):
    assert _puja(client, nom="horari.txt").status_code == 400


XML_INVALIDS = {
    "mal format": b"<Teachers_Timetable><Teacher>",
    "entitat externa": (
        b'<?xml version="1.0"?><!DOCTYPE t [<!ENTITY x SYSTEM "file:///etc/passwd">]>'
        b"<Teachers_Timetable>&x;</Teachers_Timetable>"
    ),
    "bomba d'entitats": (
        b'<?xml version="1.0"?><!DOCTYPE t [<!ENTITY a "aaaaaaaaaa">'
        b'<!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;"><!ENTITY c "&b;&b;&b;&b;&b;&b;&b;&b;&b;&b;">]>'
        b"<Teachers_Timetable>&c;</Teachers_Timetable>"
    ),
    # Codex (revisió 5, I1.7): abans, 500
    "codificació desconeguda": b'<?xml version="1.0" encoding="no-existeix"?><Teachers_Timetable/>',
    "codificació no admesa": b'<?xml version="1.0" encoding="shift_jis"?><Teachers_Timetable/>',
    # Codex (revisió 5, I1.6): es desaven amb un 200 (0 casos als XML reals)
    "arrel que no és de FET": b'<Altre><Teacher name="P"><Day name="Dilluns"><Hour name="08:00"/></Day></Teacher></Altre>',
    "hora sense nom": b'<Teachers_Timetable><Teacher name="P"><Day name="Dilluns"><Hour name=" "/></Day></Teacher>'
    b"</Teachers_Timetable>",
    "professor repetit": b'<Teachers_Timetable><Teacher name="P"><Day name="Dilluns"><Hour name="08:00"/></Day>'
    b'</Teacher><Teacher name=" P "/></Teachers_Timetable>',
    "dues activitats a la mateixa franja": b'<Teachers_Timetable><Teacher name="P">'
    b'<Day name="Dilluns"><Hour name="08:00"><Subject name="A"/></Hour></Day>'
    b'<Day name="Dilluns"><Hour name="08:00"><Subject name="B"/></Hour></Day></Teacher></Teachers_Timetable>',
}


@pytest.mark.parametrize("contingut", XML_INVALIDS.values(), ids=XML_INVALIDS.keys())
def test_es_rebutja_un_xml_mal_format_o_amb_entitats(client, centre, contingut):
    assert _puja(client, contingut=contingut).status_code == 400
    assert _xml_actual(centre) is None
    assert _fitxers(centre) == []


# ---------------------------------------------------------------- versionat


# Els espais del davant dels professors serveixen a FET per ordenar-los per
# nivells: l'aplicació llegeix els noms nets, però el fitxer es desa tal com es puja.
@pytest.mark.parametrize("espais", [0, 3], ids=["xml", "amb els espais dels noms"])
def test_pujar_desa_l_horari_tal_com_es_puja_a_l_historic_i_el_fa_vigent(client, centre, espais):
    contingut = XML.replace(b'name="Prof ', b'name="   Prof ', espais)
    assert (contingut != XML) == bool(espais)
    resp = _puja(client, nom="Curs26-27_teachers.xml", contingut=contingut)
    assert resp.status_code == 200
    cos = resp.json()
    assert cos["filename"] == "Curs26-27_teachers.xml"
    assert cos["vigent_avui"] is True
    assert cos["path"].startswith("xml_history/horari_")
    assert _xml_actual(centre) == cos["path"]
    assert (get_data_dir_for_institucio(centre) / cos["path"]).read_bytes() == contingut
    # Només queda la còpia de l'històric: ni el fitxer amb el nom original ni el temporal.
    assert _fitxers(centre) == [cos["path"]]


def test_pujar_el_mateix_horari_dues_vegades_no_crea_una_versio_nova(client, centre):
    _puja(client)
    resp = _puja(client, data_inici=(AVUI + timedelta(days=1)).isoformat())
    assert resp.status_code == 200
    assert resp.json()["resultat"] == "identic_actual"
    assert resp.json()["docents_nous"] == []  # la pantalla en mira la llargada
    assert len(_versions(centre)) == 1
    assert len(_fitxers(centre)) == 1


def test_el_primer_horari_deixa_les_hores_sense_activitat_a_no_substituir_i_es_pot_canviar(client):
    url = "/api/prioritats/no-substituir"
    assert client.get(url).json()["assignatures"] == []
    _puja(client, data_inici=(AVUI - timedelta(days=5)).isoformat())
    assert client.get(url).json()["assignatures"] == [""]
    # El centre que les vol cobrir la treu, i l'horari següent no la torna a posar
    assert client.delete(f"{url}/").status_code == 200
    resposta = _puja(client, contingut=XML.replace(b"</Teachers_Timetable>", b"\n</Teachers_Timetable>"))
    assert resposta.json()["resultat"] == "nou"
    assert client.get(url).json()["assignatures"] == []


def test_un_horari_futur_no_passa_a_ser_vigent_fins_al_seu_dia(client, centre):
    primer = _puja(client).json()["path"]
    demà = (AVUI + timedelta(days=1)).isoformat()
    resp = _puja(client, contingut=XML.replace(b"Prof 1", b"Prof 1b"), data_inici=demà)
    assert resp.json()["vigent_avui"] is False
    assert _xml_actual(centre) == primer
    assert len(_versions(centre)) == 2


def test_qui_no_es_a_l_xml_nou_se_li_proposa_acabar_l_absencia_coberta_sense_tocar_res(client, centre):
    from absencia_coberta.repositories import AbsenciaCobertaRepository

    _puja(client)
    dia = lambda n: AVUI + timedelta(days=n)  # noqa: E731
    with get_data_db_session(centre) as db:
        ids = {
            nom: AbsenciaCobertaRepository.create(db, professor, dia(inici), dia(final))
            for nom, professor, inici, final in [
                ("a_l_xml", "Prof 2", -5, 30),
                ("a_tancar", "Prof que ha plegat", -5, 30),
                ("ja_acabada", "Prof que ha plegat", -9, -3),
                ("posterior", "Prof que ha plegat", 20, 25),
            ]
        }
        db.commit()
    # Un XML idèntic no crea cap versió: res a proposar
    assert "absencies_a_tancar" not in _puja(client).json()
    resp = _puja(client, contingut=XML + b"\n", data_inici=dia(10).isoformat()).json()
    assert resp["absencies_a_tancar"] == [
        {
            "id": ids["a_tancar"],
            "professor": "Prof que ha plegat",
            "data_final": dia(30).isoformat(),
            "data_final_nova": dia(9).isoformat(),
        }
    ]
    assert resp["absencies_fora_de_l_horari"] == [
        {"professor": "Prof que ha plegat", "data_inici": dia(20).isoformat(), "data_final": dia(25).isoformat()}
    ]
    # La pujada no en modifica cap (les acaba la web, amb l'edició, si l'usuari ho confirma)
    with get_data_db_session(centre) as db:
        finals = {nom: AbsenciaCobertaRepository.get_by_id(db, i)["data_final"] for nom, i in ids.items()}
    assert finals == {"a_l_xml": dia(30), "a_tancar": dia(30), "ja_acabada": dia(-3), "posterior": dia(25)}


def test_una_versio_no_pot_comencar_abans_que_la_vigent(client):
    _puja(client)
    ahir = (AVUI - timedelta(days=1)).isoformat()
    resp = _puja(client, contingut=XML.replace(b"Prof 1", b"Prof 1b"), data_inici=ahir)
    assert resp.status_code == 400


# ------------------------------------------------ nom del fitxer segur


@pytest.mark.parametrize(
    "nom_maliciós",
    [
        "../{altre}/teachers.xml",
        "../../{altre}/teachers.xml",
        "/tmp/{altre}.xml",
    ],
)
def test_el_nom_del_fitxer_no_permet_escriure_fora_de_la_institucio(client, centre, nom_maliciós):
    altre = nova_institucio(amb_xml=True)
    xml_altre = get_data_dir_for_institucio(altre) / "teachers.xml"
    abans = xml_altre.read_bytes()

    resp = _puja(client, nom=nom_maliciós.format(altre=altre), contingut=XML)
    assert resp.status_code == 200
    assert resp.json()["filename"] == "teachers.xml" or resp.json()["filename"].endswith(".xml")

    assert xml_altre.read_bytes() == abans
    assert not (DATA_BASE_DIR.parent / f"{altre}.xml").exists()
    assert _fitxers(centre) == [resp.json()["path"]]


def test_pujar_un_fitxer_amb_el_mateix_nom_que_l_xml_vigent_no_perd_l_anterior(centre):
    # Institució que encara llegeix teachers.xml directament, sense versions.
    antiga = nova_institucio(amb_xml=True)
    client = _usuari_de(antiga)
    resp = _puja(client, nom="teachers.xml", contingut=XML.replace(b"Prof 1", b"Prof 1b"))
    assert resp.status_code == 200

    carpeta = get_data_dir_for_institucio(antiga)
    versions = sorted(_versions(antiga), key=lambda v: v["data_inici"])
    assert len(versions) == 2
    # La versió inicial conserva l'horari que hi havia abans de la pujada.
    assert (carpeta / versions[0]["path"]).read_bytes() == XML
    assert (carpeta / versions[1]["path"]).read_bytes() == XML.replace(b"Prof 1", b"Prof 1b")


def test_dues_pujades_en_el_mateix_segon_no_es_trepitgen(client, centre, rellotge_fix):
    # El nom del fitxer de l'històric porta el segon: la segona pujada
    # sobreescrivia el de la primera, que quedava amb un contingut que no era el seu
    import hashlib

    # El rellotge compartit només avança microsegons: totes les pujades
    # d'aquest test queden dins del mateix segon.
    segon = rellotge_fix.moment.replace(microsecond=0)
    avui = AVUI
    assert _puja(client, data_inici=(avui + timedelta(days=10)).isoformat()).status_code == 200
    assert (
        _puja(
            client, contingut=XML + b"\n<!-- un altre -->\n", data_inici=(avui + timedelta(days=20)).isoformat()
        ).status_code
        == 200
    )

    assert rellotge_fix.moment.replace(microsecond=0) == segon

    carpeta = get_data_dir_for_institucio(centre)
    with get_data_db_session(centre) as db:
        versions = XMLVersionRepository.list_all(db)
        assert len({v.path for v in versions}) == len(versions)
        for v in versions:
            assert hashlib.sha256((carpeta / v.path).read_bytes()).hexdigest() == v.hash_contingut


def test_pujar_un_horari_nou_diu_que_canvia_i_el_csv_ho_porta_tot(client, centre):
    primera = _puja(client).json()
    assert primera["resultat"] == "nou" and primera["diferencies"] is None  # la primera versió
    assert primera["docents_nous"] == []  # no hi ha res amb què comparar
    retocat = XML.replace(b'name="Prof 2"', b'name="Prof 99"', 1)
    with get_data_db_session(centre) as db:  # una resta d'un horari ja esborrat: es pregunta igualment
        db.add(Professor(nom="Prof 99", actiu=False))
        db.commit()
    resp = _puja(client, data_inici=(AVUI + timedelta(days=7)).isoformat(), contingut=retocat)
    assert resp.status_code == 200, resp.text
    cos = resp.json()
    difs = cos["diferencies"]
    assert difs["anterior"]["id"] == primera["versio_id"]
    assert (difs["recomptes"]["professor_afegit"], difs["recomptes"]["professor_retirat"]) == (1, 1)
    assert difs["recomptes"]["total"] == 2
    assert [(d["professor"], d["canvi"]) for d in difs["primeres"]] == [
        ("Prof 2", "professor_retirat"),
        ("Prof 99", "professor_afegit"),
    ]

    # Es pregunta si ha de sortir al gestor només pel que el centre no havia tingut mai
    assert cos["docents_nous"] == [{"nom": "Prof 99", "nom_cru": "Prof 99"}]
    torna = _puja(client, data_inici=(AVUI + timedelta(days=14)).isoformat())
    assert torna.json()["docents_nous"] == []  # Prof 2 ja hi havia estat

    # Els que només són a un horari futur, a part i amb la data (abans no sortien fins que arribava)
    professors = client.get("/api/horari/professors/all").json()
    des_de = (AVUI + timedelta(days=7)).isoformat()
    assert professors["professors_futurs"] == [{"nom": "Prof 99", "nom_cru": "Prof 99", "des_de": des_de}]
    assert "Prof 99" not in professors["professors"]

    versions = client.get("/api/settings/xml-versions").json()["versions"]
    assert [v["anterior_id"] for v in versions][:2] == [None, primera["versio_id"]]

    csv = client.get(f"/api/settings/xml-versions/{cos['versio_id']}/diferencies.csv")
    assert csv.status_code == 200
    data = (AVUI + timedelta(days=7)).isoformat()
    assert csv.headers["content-disposition"] == f'attachment; filename="horari-diferencies-{data}.csv"'
    text = csv.content.decode("utf-8")
    assert text.startswith("﻿Dia;Hora;Professor;Canvi;Abans;Després\r\n")
    assert text.count("\r\n") == 3
    sense_anterior = client.get(f"/api/settings/xml-versions/{primera['versio_id']}/diferencies.csv")
    assert (sense_anterior.status_code, sense_anterior.json()["codi"]) == (404, "versio_sense_anterior")


@pytest.mark.parametrize("amb_docents", [False, True])
def test_en_esborrar_un_horari_es_poden_treure_els_docents_que_nomes_hi_eren(client, centre, amb_docents):
    """Un horari pujat per error deixava per sempre els docents amb què algú ja havia treballat."""
    _puja(client)
    erroni = XML.replace(b'name="Prof 2"', b'name="Prof 98"', 1).replace(b'name="Prof 3"', b'name="Prof 99"', 1)
    versio = _puja(client, data_inici=(AVUI + timedelta(days=1)).isoformat(), contingut=erroni).json()["versio_id"]
    url = f"/api/settings/xml-versions/{versio}"
    dia = AVUI + timedelta(days=1)
    with get_data_db_session(centre) as db:
        db.add_all(Professor(nom=nom, actiu=False) for nom in ("Prof 98", "Prof 99"))
        db.add(Substitucio(data=dia, hora="09:00", professor_absent="Prof 99", substitut="Prof 5"))
        db.add(Substitucio(data=dia, hora="10:00", professor_absent="Prof 5", substitut="Prof 99"))
        db.commit()

    # Prof 98 no té res: se'n va sempre, sense preguntar
    assert client.get(f"{url}/docents").json()["docents"] == [
        {
            "nom": "Prof 99",
            "registres": {"substitucions_absent": 1, "substitucions_substitut": 1},
            "inici": dia.isoformat(),
            "final": dia.isoformat(),
        }
    ]
    assert client.delete(url, params={"amb_docents": amb_docents}).status_code == 200
    with get_data_db_session(centre) as db:
        noms = {p.nom for p in db.query(Professor)}
        files = sorted((s.professor_absent, s.substitut) for s in db.query(Substitucio))
    assert noms & {"Prof 98", "Prof 99"} == (set() if amb_docents else {"Prof 99"})
    assert files == ([("Prof 5", "")] if amb_docents else [("Prof 5", "Prof 99"), ("Prof 99", "Prof 5")])


def test_l_anterior_de_l_historic_es_la_mateixa_que_la_de_la_consulta(centre):
    # Sense consulta per versió: la mateixa que versio_anterior, també amb un forat
    # a la cadena (que encadena no deixa, però la funció no ho suposa)
    from datetime import date

    from horari.services import llista_versions, versio_anterior

    with get_data_db_session(centre) as db:
        for inici, fi in (
            (date(2026, 1, 1), date(2026, 2, 28)),
            (date(2026, 3, 1), date(2026, 3, 31)),
            (date(2026, 5, 1), None),
        ):
            XMLVersionRepository.create(db, f"v{inici}.xml", inici).data_fi = fi
        db.flush()
        esperat = [(a.id if (a := versio_anterior(db, v)) else None) for v in XMLVersionRepository.list_all(db)]
        assert [v["anterior_id"] for v in llista_versions(db)["versions"]] == esperat
        assert esperat[0] is None and esperat[1] is not None and esperat[2] is None


def test_si_falta_el_fitxer_de_la_versio_anterior_la_pujada_es_desa_i_avisa(client, centre):
    # Codex V1: la versió nova ja era desada i la comparació amb l'anterior
    # donava un error 500 (i repetir la pujada topava amb la data)
    primer = _puja(client).json()["path"]
    (get_data_dir_for_institucio(centre) / primer).unlink()
    demà = (AVUI + timedelta(days=1)).isoformat()
    resp = _puja(client, contingut=XML.replace(b"Prof 1", b"Prof 1b"), data_inici=demà)
    assert resp.status_code == 200, resp.text
    cos = resp.json()
    assert cos["resultat"] == "nou" and cos["diferencies"] is None
    assert cos["diferencies_no_comparades"] is True
    assert len(_versions(centre)) == 2


def test_un_cami_heretat_de_fora_del_centre_no_es_llegeix_ni_es_copia(client, centre):
    # Codex (revisió 5, I1.3): la lectura rebutjava un camí de fora de la carpeta del
    # centre, però el CSV de diferències l'obria i la pujada el copiava a l'històric
    altre = nova_institucio(amb_xml=True)
    alie = str(get_data_dir_for_institucio(altre) / "teachers.xml")
    with get_data_db_session(centre) as db:
        ConfiguracioRepository.set(db, "xml_horari_path", alie)
        db.commit()
    primera = _puja(client).json()
    # Sense la versió inicial copiada de l'altre centre (abans, «identic_anterior»)
    assert primera["resultat"] == "nou" and len(_versions(centre)) == 1
    with get_data_db_session(centre) as db:
        versio = XMLVersionRepository.list_all(db)[0]
        versio.path = alie  # una versió antiga que apunta fora
        db.commit()
    segona = _puja(
        client, contingut=XML.replace(b"Prof 1", b"Prof 1b"), data_inici=(AVUI + timedelta(days=1)).isoformat()
    )
    assert segona.json()["diferencies_no_comparades"] is True
    csv = client.get(f"/api/settings/xml-versions/{segona.json()['versio_id']}/diferencies.csv")
    assert (csv.status_code, csv.json()["codi"]) == (400, "xml_missing")


def test_s_accepta_l_arrel_teachers_d_un_altre_format_de_fet(client):
    # La tenen 10 XML reals d'un centre
    contingut = XML.replace(b"<Teachers_Timetable>", b"<Teachers>").replace(b"</Teachers_Timetable>", b"</Teachers>")
    assert _puja(client, contingut=contingut).status_code == 200
