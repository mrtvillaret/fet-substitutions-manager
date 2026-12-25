"""
Tests dels PDF (pdf/router.py i pdf/informes.py): el text que escriuen els
usuaris (camps de vigilàncies, substitut, comentaris) ha d'arribar al PDF com
a text, no interpretat com a etiquetes de ReportLab. Abans, un simple
"Examen <font" feia fallar el PDF de tot el dia, i "<img src=...>" feia que el
generador llegís fitxers del servidor.
"""

from datetime import date

import pytest
from suport_api import client_per, crea_app, crea_usuari, entra, nova_institucio, text_pdf
from suport_noms import unic

from pdf import domain as pdf_domain
from pdf import generacio, informes, services, taula
from pdf import router as pdf
from rate_limit import limiter
from substitucions import router as substitucions
from vigilancies.router import router as vigilancies_router

APP = crea_app(vigilancies_router, substitucions.router, pdf.router, informes.router)
DATA_DIA = date(2026, 4, 20)  # dilluns
DATA = DATA_DIA.isoformat()
TEXT_PERILLÓS = "Aula <font"  # etiqueta sense tancar
IMATGE = "<img src='/etc/hostname' width='9' height='9'/>"
MARCATGE = "<b>negreta</b>"

PDFS = [
    f"/api/pdf/vigilancies/{DATA}",
    f"/api/pdf/complete/{DATA}",
    f"/api/pdf/vigilancies/interval?data_inici={DATA}&data_final={DATA}",
    f"/api/informes/direccio?data_inici={DATA}&data_final={DATA}",
    f"/api/informes/professor?data_inici={DATA}&data_final={DATA}&mostrar_taules=true",
]


@pytest.fixture(autouse=True)
def _limiter_net():
    limiter.reset()
    yield


@pytest.fixture
def centre():
    return nova_institucio(amb_xml=True)


@pytest.fixture
def client(centre):
    nom = f"admin_{unic()}"
    crea_usuari(nom, centre, "admin")
    return entra(client_per(APP), nom)


def _prepara(client, valor, centre):
    """Vigilància i substitució amb `valor` a tots els camps de text lliure."""
    import xml.etree.ElementTree as ET

    from database import get_data_dir_for_institucio
    from horari.context import invalidar_horari

    # El substitut ha de ser a l'XML. El nom continua portant el text
    # potencialment perillós que el PDF ha de tractar com a text literal.
    xml = get_data_dir_for_institucio(centre) / "teachers.xml"
    arbre = ET.parse(xml)
    ET.SubElement(arbre.getroot(), "Teacher", name=valor)
    arbre.write(xml, encoding="utf-8")
    invalidar_horari(centre)
    resp = client.post(
        f"/api/vigilancies/{DATA}",
        json={
            "hora": "10:00",
            "tipus": valor,
            "grups": valor,
            "aula": valor,
            "vigilant": "Prof 21",
            "comentaris": valor,
            "nivell": valor,
        },
    )
    assert resp.status_code == 200, resp.text
    client.put(f"/api/substitucions/{DATA}/absencies/Prof 15", json={"hores_absencia": ["11:30"], "updated_at_map": {}})
    assert any(
        s["hora"] == "11:30" for s in client.get(f"/api/substitucions/{DATA}", params={"include_all": True}).json()
    )
    resp = client.put(
        f"/api/substitucions/{DATA}/11:30/Prof 15", json={"substitut": valor, "comentaris": valor, "force": True}
    )
    assert resp.status_code == 200, resp.text


def test_compta_les_vigilancies_sense_nivell_de_l_interval(client, centre):
    from database import get_data_db_session
    from models import Vigilancia

    with get_data_db_session(centre) as db:
        db.add_all(
            [
                Vigilancia(
                    data=date.fromisoformat(DATA),
                    hora="10:00",
                    tipus="Antiga",
                    grups="",
                    aula="A1",
                    nivell="",
                ),
                Vigilancia(
                    data=date.fromisoformat(DATA),
                    hora="11:30",
                    tipus="Amb nivell",
                    grups="1-ESO-A",
                    aula="A2",
                    nivell="1-ESO",
                ),
            ]
        )
        db.commit()

    resp = client.get(
        "/api/pdf/vigilancies/comptes-sense-nivell",
        params={"data_inici": DATA, "data_final": DATA},
    )

    assert resp.status_code == 200, resp.text
    assert resp.json() == {"sense_nivell": 1}


@pytest.mark.parametrize("ruta", PDFS)
@pytest.mark.parametrize("valor", [TEXT_PERILLÓS, IMATGE, MARCATGE])
def test_el_text_dels_usuaris_no_trenca_ni_s_interpreta_al_pdf(client, centre, ruta, valor):
    _prepara(client, valor, centre)
    resp = client.get(ruta)
    assert resp.status_code == 200, resp.text[:300]
    assert resp.headers["content-type"] == "application/pdf"
    if valor == MARCATGE:
        # Com a text: abans, el nivell o el nom de la franja feien la lletra negreta
        assert "<b>negreta</b>" in "".join(text_pdf(resp.content)), ruta


def test_la_franja_el_nivell_del_titol_i_el_nom_del_centre_surten_com_a_text(client, centre):
    # Codex (revisió 5, I2.1): l'hora i el nivell del títol de l'interval, i el nom del
    # centre al peu de l'informe, arribaven al PDF sense escapar
    from urllib.parse import quote

    from configuracio.repositories import ConfiguracioRepository
    from database import get_data_db_session
    from models import Vigilancia

    with get_data_db_session(centre) as db:
        db.add(Vigilancia(data=DATA_DIA, hora=MARCATGE, tipus="Examen", grups="", aula="A1", nivell=MARCATGE))
        ConfiguracioRepository.set(db, "institucio_display_name", MARCATGE)
        db.commit()
    interval = f"/api/pdf/vigilancies/interval?data_inici={DATA}&data_final={DATA}&nivells={quote(MARCATGE)}"
    text = "".join(text_pdf(client.get(interval).content))
    assert f"\\({MARCATGE}\\)" in text and f"Hora {MARCATGE}" in text
    peu = "".join(text_pdf(client.get(f"/api/informes/direccio?data_inici={DATA}&data_final={DATA}").content))
    assert peu.count(MARCATGE) == 2  # la capçalera i el peu


@pytest.mark.parametrize(
    "ruta, prefix",
    [
        (f"/api/pdf/complete/{DATA}", f"complet_{DATA}_"),
        (
            f"/api/pdf/vigilancies/interval?data_inici={DATA}&data_final={DATA}",
            f"vigilancies_interval_{DATA}_a_{DATA}_",
        ),
        (
            f"/api/informes/direccio?data_inici={DATA}&data_final={DATA}",
            f"informe_direccio_{DATA}_{DATA}.pdf",
        ),
    ],
)
def test_les_descarregues_pdf_porten_un_nom_de_fitxer(client, centre, ruta, prefix):
    _prepara(client, "Física", centre)

    resposta = client.get(ruta)

    assert resposta.status_code == 200, resposta.text[:300]
    assert resposta.headers["content-type"] == "application/pdf"
    disposicio = resposta.headers["content-disposition"]
    assert disposicio.startswith("attachment;")
    assert prefix in disposicio
    assert disposicio.rstrip('"').endswith(".pdf")


def test_pdf_del_dia_i_pantalla_mostren_les_mateixes_substitucions(client, centre):
    from database import get_data_db_session
    from grups.repositories import GrupsAlliberatsRepository
    from models import Substitucio
    from prioritats.repositories import NoSubstituirRepository

    files = [
        ("Prof 1", "Guàrdia", "1-ESO-A", "ABSENCIA"),
        ("Prof 2", "Català", " 1-ESO-B ", "ABSENCIA"),
        ("Prof 3", "VIGILÀNCIA", "1-ESO-B", "VIGILANCIA_ABSENT"),
    ]
    with get_data_db_session(centre) as db:
        NoSubstituirRepository.create(db, "Guàrdia", vigent_des_de=date.fromisoformat(DATA))
        GrupsAlliberatsRepository.afegeix(db, DATA_DIA, "09:00", "1-ESO-B")
        for professor, assignatura, grup, tipus in files:
            db.add(
                Substitucio(
                    data=date.fromisoformat(DATA),
                    hora="09:00",
                    professor_absent=professor,
                    assignatura=assignatura,
                    grup=grup,
                    tipus_absencia=tipus,
                )
            )
        db.commit()

    pantalla = client.get(f"/api/substitucions/{DATA}")
    assert pantalla.status_code == 200, pantalla.text
    visibles = [(fila["professor_absent"], fila["tipus_absencia"]) for fila in pantalla.json()]
    assert visibles == [("Prof 3", "VIGILANCIA_ABSENT")]

    pdf_dia = client.get(
        f"/api/pdf/complete/{DATA}",
        params={"format": "dia", "include_vigilancies": False, "show_conflicts": False},
    )
    assert pdf_dia.status_code == 200, pdf_dia.text[:300]
    textos = text_pdf(pdf_dia.content)
    assert {professor for professor, *_ in files if professor in textos} == {professor for professor, _ in visibles}


# ------------------------------------------------ espai per escriure a mà


def _text_pdf(contingut: bytes) -> str:
    """Text del PDF amb pdftotext (poppler-utils); sense l'eina, el test se salta."""
    import shutil
    import subprocess

    if not shutil.which("pdftotext"):
        pytest.skip("cal pdftotext (poppler-utils)")
    return subprocess.run(["pdftotext", "-", "-"], input=contingut, capture_output=True, check=True).stdout.decode()


@pytest.mark.parametrize(
    "vigilancia, esperat",
    [
        ({"nivell": "GENERAL", "grups": "1-ESO-A"}, "GENERAL"),
        ({"nivell": "Nivell propi", "grups": "1-ESO-A"}, "Nivell propi"),
        ({"nivell": "", "grups": "1-ESO-A"}, ""),
        ({"grups": "1-ESO-A"}, ""),
    ],
)
def test_el_curs_de_la_vigilancia_es_el_nivell_sense_deduccions(vigilancia, esperat):
    from vigilancies.files import FilaVigilancia

    assert taula.curs_vigilancia(FilaVigilancia(**vigilancia)) == esperat


def test_l_informe_de_direccio_no_llegeix_la_configuracio_d_examens(centre, monkeypatch):
    from configuracio_examens.repositories import MasterConfigRepository
    from database import get_data_db_session
    from models import Substitucio

    with get_data_db_session(centre) as db:
        db.add_all(
            [
                Substitucio(
                    data=date.fromisoformat(DATA),
                    hora="08:00",
                    professor_absent="Prof 1",
                    grup="2-ESO-A",
                    tipus_absencia="ABSENCIA",
                ),
                Substitucio(
                    data=date.fromisoformat(DATA),
                    hora="09:00",
                    professor_absent="Prof 2",
                    grup="1-BAT-A",
                    tipus_absencia="ABSENCIA",
                ),
            ]
        )
        db.commit()

        def falla(*_args, **_kwargs):
            raise AssertionError("l'informe no ha de llegir la configuració d'exàmens")

        monkeypatch.setattr(MasterConfigRepository, "get_master_config", falla)
        dades = services.dades_direccio(db, DATA_DIA, DATA_DIA, [])

    assert [g["nom"] for g in dades["grups_data"]["grups_ordenats"]] == ["1-BAT-A", "2-ESO-A"]
    assert all("nivell" not in grup for grup in dades["grups_data"]["grups_ordenats"])


def _hores_del_pdf(client, **params):
    client.put(f"/api/substitucions/{DATA}/absencies/Prof 15", json={"hores_absencia": ["11:30"], "updated_at_map": {}})
    resp = client.get(f"/api/pdf/complete/{DATA}", params=params)
    assert resp.status_code == 200, resp.text[:300]
    return [linia for linia in _text_pdf(resp.content).splitlines() if linia.startswith("Hora ")]


def test_per_defecte_nomes_surten_les_hores_amb_substitucions(client):
    assert _hores_del_pdf(client) == ["Hora 11:30"]


def test_amb_espai_a_ma_surten_les_hores_on_hi_pot_haver_substitucions(client):
    # Dilluns a l'horari d'exemple: hi ha classe a totes les hores menys al pati,
    # a les 13:30, a les 14:30 i a les 17:00, on ningú no té cap activitat.
    hores = _hores_del_pdf(client, blank_rows=True)
    assert sorted(hores) == sorted(f"Hora {h}" for h in ["08:00", "09:00", "10:00", "11:30", "12:30", "15:00", "16:00"])


def test_l_espai_a_ma_no_afecta_el_pdf_nomes_de_vigilancies(client):
    assert _hores_del_pdf(client, blank_rows=True, include_substitutions=False) == []


def test_el_pdf_de_vigilancies_amb_les_seves_substitucions(client, centre):
    from database import get_data_db_session
    from models import Substitucio
    from vigilancies.repositories import VigilanciaRepository

    vigilancia = {"hora": "10:00", "tipus": "Física", "grups": "2-BAT-A", "aula": "A01", "vigilant": "Prof 21"}
    with get_data_db_session(centre) as db:
        VigilanciaRepository.create(db, DATA_DIA, {**vigilancia, "nivell": "2-BAT"})
        VigilanciaRepository.create(
            db, DATA_DIA, {**vigilancia, "aula": "A02", "vigilant": "Prof 22", "nivell": "2-BAT"}
        )
        # Les classes que deixen els vigilants: una amb grup i una guàrdia, sense grup
        for absent, grup, assignatura, substitut in [
            ("Prof 21", "1-ESO-A", "Anglès", "Prof 31"),
            ("Prof 22", "", "Guàrdia", "Prof 32"),
        ]:
            db.add(
                Substitucio(
                    data=DATA_DIA,
                    hora="10:00",
                    professor_absent=absent,
                    grup=grup,
                    assignatura=assignatura,
                    substitut=substitut,
                    tipus_absencia="VIGILANCIA",
                )
            )
        db.commit()

    resp = client.get(f"/api/pdf/vigilancies/{DATA}", params={"include_substitucions": True})
    assert resp.status_code == 200, resp.text[:300]
    text = _text_pdf(resp.content)
    assert "Prof 31" in text
    assert "Prof 32" in text


# ------------------------------------------------ format «taula del dia»


def _text_dia(client, **params):
    client.put(f"/api/substitucions/{DATA}/absencies/Prof 15", json={"hores_absencia": ["11:30"], "updated_at_map": {}})
    client.post(
        f"/api/vigilancies/{DATA}",
        json={
            "hora": "10:00",
            "tipus": "Física",
            "grups": "2-BAT-A",
            "aula": "A01",
            "vigilant": "Prof 21",
            "nivell": "2-BAT",
        },
    )
    resp = client.get(f"/api/pdf/complete/{DATA}", params={"format": "dia", **params})
    assert resp.status_code == 200, resp.text[:300]
    return _text_pdf(resp.content)


def test_format_dia_una_taula_amb_substitucions_i_vigilancies(client):
    text = _text_dia(client)
    assert "Hora 11:30" not in text  # sense títols per hora
    assert "Prof 15" in text and "Física" in text and "Prof 21" in text
    assert "Absent / Curs" in text and "Substitut / Vigilant" in text  # una sola capçalera
    assert "En cursiva i amb fons de color: exàmens" in text  # nota de les vigilàncies
    # Sense espai a mà, només les hores amb files. Abans hi sortien totes les hores
    # amb classe, amb una fila en blanc (i una hora buida quan les seves absències no es mostraven)
    linies = [linia.strip() for linia in text.splitlines()]
    assert "10:00" in linies and "11:30" in linies
    for hora in ("08:00", "09:00", "12:30", "15:00", "16:00", "17:00", "PATI"):
        assert hora not in linies


@pytest.mark.parametrize(
    "idioma, etiquetes",
    [
        ("es", ["Ausente / Curso", "Grupo / Aula", "Sustituto / Vigilante", "exámenes, actividades especiales"]),
        ("en", ["Absent / Course", "Group / Classroom", "Substitute / Invigilator", "exams, special activities"]),
        ("it", ["Assente / Anno", "Gruppo / Aula", "Supplente / Sorvegliante", "esami, attività speciali"]),
    ],
)
def test_la_capcalera_combinada_i_la_nota_es_tradueixen(client, centre, idioma, etiquetes):
    from configuracio.repositories import ConfiguracioRepository
    from database import get_data_db_session

    with get_data_db_session(centre) as db:
        ConfiguracioRepository.set(db, "idioma", idioma)
        db.commit()
    text = " ".join(_text_dia(client).split())
    for etiqueta in etiquetes:
        assert etiqueta in text, (etiqueta, text[:400])


def test_format_dia_amb_espai_a_ma_mostra_les_hores_detectades(client):
    linies = [linia.strip() for linia in _text_dia(client, blank_rows=True).splitlines()]
    for hora in ("08:00", "15:00", "16:00"):
        assert hora in linies
    # (per línies: el peu «Generat ... a les 17:05» no ha de comptar)
    assert "17:00" not in linies and "PATI" not in linies


def test_format_desconegut_dona_400(client):
    assert client.get(f"/api/pdf/complete/{DATA}", params={"format": "x"}).status_code == 400


def test_format_dia_amb_lletra_mes_gran(client):
    text = _text_dia(client, mida_lletra=1.35)
    assert "Prof 15" in text and "Prof 21" in text


def test_mida_de_lletra_desconeguda_dona_400(client):
    resp = client.get(f"/api/pdf/complete/{DATA}", params={"format": "dia", "mida_lletra": 3})
    assert resp.status_code == 400


@pytest.mark.parametrize(
    "ruta, params",
    [
        (f"/api/pdf/complete/{DATA}", {}),
        (f"/api/pdf/vigilancies/{DATA}", {}),
        ("/api/pdf/vigilancies/interval", {"data_inici": DATA, "data_final": DATA}),
    ],
)
@pytest.mark.parametrize("opcio", [{"format": "x"}, {"mida_lletra": 3}])
def test_un_format_o_una_mida_desconeguts_no_deixen_directoris_temporals(
    client, centre, monkeypatch, tmp_path, ruta, params, opcio
):
    _prepara(client, "Física", centre)
    monkeypatch.setattr(pdf_domain.tempfile, "gettempdir", lambda: str(tmp_path))

    resposta = client.get(ruta, params={**params, **opcio})

    assert resposta.status_code == 400
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "ruta, params",
    [
        (f"/api/pdf/complete/{DATA}", {}),
        (f"/api/pdf/vigilancies/{DATA}", {}),
        ("/api/pdf/vigilancies/interval", {"data_inici": DATA, "data_final": DATA}),
        ("/api/informes/direccio", {"data_inici": DATA, "data_final": DATA}),
        ("/api/informes/professor", {"data_inici": DATA, "data_final": DATA}),
    ],
)
def test_una_fallada_en_dibuixar_el_pdf_no_deixa_directoris_temporals(
    client, centre, monkeypatch, tmp_path, ruta, params
):
    _prepara(client, "Física", centre)
    monkeypatch.setattr(pdf_domain.tempfile, "gettempdir", lambda: str(tmp_path))

    def falla(*args, **kwargs):
        raise RuntimeError("fallada simulada")

    monkeypatch.setattr(generacio.PDFCompletExporter, "exportar", falla)
    monkeypatch.setattr(informes, "generar_informe_pdf", falla)
    monkeypatch.setattr(informes, "generar_informe_professors_pdf", falla)

    # El client de proves torna a llançar l'excepció (al servidor és un 500)
    with pytest.raises(RuntimeError, match="fallada simulada"):
        client.get(ruta, params=params)

    assert list(tmp_path.iterdir()) == []


def test_pdf_complet_sense_cap_seccio_dona_400(client):
    resposta = client.get(
        f"/api/pdf/complete/{DATA}",
        params={"include_substitutions": False, "include_vigilancies": False},
    )

    assert resposta.status_code == 400
    assert resposta.json()["detail"] == "Cal incloure almenys una secció al PDF"


# ------------------------------------------- disponibles de tots els dies


def test_el_pdf_de_disponibles_de_tots_els_dies_comenca_a_la_data_donada(client):
    resp = client.post("/api/pdf/disponibles-tots-dies", json={"data_inici": DATA})
    assert resp.status_code == 200, resp.text[:300]
    assert resp.headers["content-type"] == "application/pdf"


def test_el_pdf_de_disponibles_amb_una_data_mal_escrita_dona_400(client):
    # Abans començava avui sense dir res
    assert client.post("/api/pdf/disponibles-tots-dies", json={"data_inici": "20/04/2026"}).status_code == 400


def test_disponibles_informa_del_dia_que_falla_i_esborra_el_temporal(client, monkeypatch, tmp_path):
    def falla_dia(self):
        raise RuntimeError("fallada simulada")

    monkeypatch.setattr(pdf.Dia, "gestors", falla_dia)
    monkeypatch.setattr(pdf_domain.tempfile, "gettempdir", lambda: str(tmp_path))

    resposta = client.post("/api/pdf/disponibles-tots-dies", json={"data_inici": DATA})

    assert resposta.status_code == 500
    assert DATA in resposta.json()["detail"]
    assert list(tmp_path.iterdir()) == []


# ------------------------------------------------ ordre de les substitucions


@pytest.mark.parametrize(
    "ordre, esperat",
    [
        # 10:00: Prof 15 fa Anglès amb 3-ESO-A i Prof 1, E.F. amb 3-ESO-C
        (None, ["Prof 15", "Prof 1"]),  # sense ordre: per curs
        ("curs", ["Prof 15", "Prof 1"]),
        ("professor", ["Prof 1", "Prof 15"]),
    ],
)
def test_el_pdf_segueix_l_ordre_triat_a_la_pantalla(client, ordre, esperat):
    import re

    for professor in ("Prof 15", "Prof 1"):
        client.put(
            f"/api/substitucions/{DATA}/absencies/{professor}", json={"hores_absencia": ["10:00"], "updated_at_map": {}}
        )
    resp = client.get(f"/api/pdf/complete/{DATA}", params={"ordre": ordre} if ordre else {})
    assert resp.status_code == 200, resp.text[:300]
    text = _text_pdf(resp.content)
    posicions = {p: re.search(rf"{p}(?!\d)", text).start() for p in ("Prof 15", "Prof 1")}
    assert sorted(posicions, key=posicions.get) == esperat


def test_un_ordre_desconegut_dona_400(client):
    assert client.get(f"/api/pdf/complete/{DATA}", params={"ordre": "nom"}).status_code == 400


def test_interval_carrega_l_horari_vigent_de_cada_data(client, monkeypatch):
    data_seguent = "2026-04-21"
    for data in (DATA, data_seguent):
        resposta = client.post(
            f"/api/vigilancies/{data}",
            json={
                "hora": "10:00",
                "tipus": "Física",
                "grups": "2-BAT-A",
                "aula": "A01",
                "vigilant": "Prof 21",
                "nivell": "2-BAT",
            },
        )
        assert resposta.status_code == 200, resposta.text

    original = pdf.Dia.del_centre
    dates_carregades = []

    def registra_data(data, institucio):
        dates_carregades.append(data)
        return original(data, institucio)

    monkeypatch.setattr(pdf.Dia, "del_centre", registra_data)
    resposta = client.get(
        "/api/pdf/vigilancies/interval",
        params={"data_inici": DATA, "data_final": data_seguent},
    )
    assert resposta.status_code == 200, resposta.text[:300]
    assert set(dates_carregades) >= {date.fromisoformat(DATA), date.fromisoformat(data_seguent)}


def test_interval_informa_si_l_exportador_no_genera_fitxer(client, monkeypatch, tmp_path):
    resposta = client.post(
        f"/api/vigilancies/{DATA}",
        json={
            "hora": "10:00",
            "tipus": "Física",
            "grups": "2-BAT-A",
            "aula": "A01",
            "vigilant": "Prof 21",
            "nivell": "2-BAT",
        },
    )
    assert resposta.status_code == 200, resposta.text
    export_dir = tmp_path / "export"
    export_dir.mkdir()
    monkeypatch.setattr(pdf_domain.tempfile, "mkdtemp", lambda **_: str(export_dir))
    monkeypatch.setattr(generacio.PDFCompletExporter, "exportar", lambda *args, **kwargs: "")

    resposta = client.get(
        "/api/pdf/vigilancies/interval",
        params={"data_inici": DATA, "data_final": DATA},
    )

    assert resposta.status_code == 500
    assert resposta.json()["detail"] == "No s'ha generat el fitxer PDF de l'interval"
    assert not export_dir.exists()


@pytest.mark.parametrize("informe", ["direccio", "professor"])
def test_informes_rebutgen_un_interval_invertit(client, informe):
    resposta = client.get(
        f"/api/informes/{informe}",
        params={"data_inici": "2026-04-21", "data_final": DATA},
    )

    assert resposta.status_code == 400
    assert resposta.json()["detail"] == "La data inicial ha de ser anterior o igual a la final"


def test_informe_direccio_compta_nomes_les_absencies_cobertes_de_l_interval(client, centre):
    import sqlite3

    from database import get_data_db_session, get_data_dir_for_institucio

    conn = sqlite3.connect(get_data_dir_for_institucio(centre) / "gestor.db")
    conn.executemany(
        "INSERT INTO professors_baixa (professor, data_inici, data_final) VALUES (?, ?, ?)",
        [
            ("Abans", "2026-03-01", "2026-03-10"),
            ("Dins", "2026-04-15", "2026-04-22"),
            ("Després", "2026-05-01", "2026-05-10"),
        ],
    )
    conn.commit()
    conn.close()

    with get_data_db_session(centre) as db:
        dades = services.dades_direccio(db, DATA_DIA, DATA_DIA, [])

    assert dades["stats"]["total_baixes"] == 1


def test_els_informes_llegeixen_les_substitucions_per_data(centre):
    # Una substitució creada més tard d'un dia anterior va abans: l'ordre
    # decideix els empats dels rànquings de l'informe de direcció
    from database import get_data_db_session
    from models import Substitucio
    from recomptes.repositories import RecomptesRepository

    with get_data_db_session(centre) as db:
        for dia, professor in ((date(2026, 3, 3), "Prof 2"), (date(2026, 3, 2), "Prof 1")):
            db.add(Substitucio(data=dia, hora="08:00", professor_absent=professor, tipus_absencia="ABSENCIA"))
        db.commit()
        files = RecomptesRepository.substitucions_entre(db, date(2026, 3, 1), date(2026, 3, 31))

    assert [(f.data, f.professor_absent) for f in files] == [(date(2026, 3, 2), "Prof 1"), (date(2026, 3, 3), "Prof 2")]


def test_l_informe_d_un_professor_nomes_inclou_aquell_professor(centre):
    # Abans filtrava per un tros del nom: «Prof 1» també treia Prof 10 i Prof 15
    from database import get_data_db_session
    from models import Substitucio

    with get_data_db_session(centre) as db:
        for professor in ("Prof 1", "Prof 10", "Prof 15"):
            db.add(
                Substitucio(
                    data=date(2026, 4, 20),
                    hora="08:00",
                    professor_absent=professor,
                    grup="1-ESO-A",
                    assignatura="Català",
                    tipus_absencia="ABSENCIA",
                )
            )
        db.commit()

        def noms(professor):
            return [p["nom"] for p in services.dades_professors(db, DATA_DIA, DATA_DIA, professor)]

        assert noms("Prof 1") == ["Prof 1"]
        assert noms(" prof 1 ") == ["Prof 1"]
        assert noms("Prof") == []
        assert noms(None) == ["Prof 1", "Prof 10", "Prof 15"]


def test_l_informe_de_direccio_absencies_i_cobertura_de_absencies_i_serveis_i_fetes_de_tots_els_tipus(centre):
    # Absències i cobertura: només absències i serveis (una vigilància de
    # vigilant absent es pot resoldre reassignant-la, sense substitució).
    # Substitucions fetes: totes les files amb substitut, la feina de cada
    # professor (FUNCIONAMENT.md, apartat 6)
    from database import get_data_db_session
    from models import Substitucio

    files = [
        ("ABSENCIA", "Prof 1", "Prof 5", "08:00"),
        ("SERVEI", "Prof 2", "", "09:00"),
        ("VIGILANCIA_ABSENT", "Prof 3", "Prof 6", "10:00"),
        ("ENCADENADA", "Prof 5", "Prof 7", "08:00"),
        ("VIGILANCIA", "Prof 8", "Prof 9", "11:30"),
    ]
    with get_data_db_session(centre) as db:
        for tipus, absent, substitut, hora in files:
            db.add(
                Substitucio(
                    data=date(2026, 4, 20),
                    hora=hora,
                    professor_absent=absent,
                    substitut=substitut,
                    grup="1-ESO-A",
                    assignatura="Català",
                    tipus_absencia=tipus,
                )
            )
        db.commit()
        dades = services.dades_direccio(db, DATA_DIA, DATA_DIA, [])

    stats = dades["stats"]
    assert (stats["total_absencies"], stats["total_serveis"]) == (1, 1)
    assert (stats["total_necessiten"], stats["total_substitucions"], stats["cobertura_pct"]) == (2, 1, 50)
    assert [(m["absencies"], m["serveis"], m["substitucions"], m["cobertura"]) for m in dades["per_mes"]] == [
        (1, 1, 1, 50)
    ]
    assert set(dades["per_hora"]) == {"08:00", "09:00"}
    assert "per_dia" not in dades  # (no el dibuixa ningú)
    assert sum(v["absencies"] for v in dades["per_dia_hora"].values()) == 2
    assert [p["nom"] for p in dades["professors_substitucions"]] == ["Prof 5", "Prof 6", "Prof 7", "Prof 9"]
    assert {p: sum(mesos.values()) for p, mesos in dades["per_substitut_mes"].items()} == {
        "Prof 5": 1,
        "Prof 6": 1,
        "Prof 7": 1,
        "Prof 9": 1,
    }
    assert [(g["absencies"], g["cobertes"]) for g in dades["grups_data"]["grups_ordenats"]] == [(2, 1)]


def test_l_informe_per_professor_absencies_i_serveis_i_fetes_de_tots_els_tipus(centre):
    # El mateix criteri que l'informe de direcció (FUNCIONAMENT.md, apartat 6)
    from database import get_data_db_session
    from models import Substitucio

    files = [
        ("ABSENCIA", "Prof 1", "Prof 5", "08:00"),
        ("VIGILANCIA_ABSENT", "Prof 1", "Prof 6", "10:00"),
        ("VIGILANCIA_ABSENT", "Prof 3", "Prof 5", "11:30"),
        ("ENCADENADA", "Prof 5", "Prof 7", "08:00"),
    ]
    with get_data_db_session(centre) as db:
        for tipus, absent, substitut, hora in files:
            db.add(
                Substitucio(
                    data=date(2026, 4, 20),
                    hora=hora,
                    professor_absent=absent,
                    substitut=substitut,
                    grup="1-ESO-A",
                    assignatura="Català",
                    tipus_absencia=tipus,
                )
            )
        db.commit()
        dades = {p["nom"]: p for p in services.dades_professors(db, DATA_DIA, DATA_DIA)}

    assert set(dades) == {"Prof 1", "Prof 5", "Prof 6", "Prof 7"}
    assert [s.tipus_absencia for s in dades["Prof 1"]["absencies"]] == ["ABSENCIA"]
    assert [s.hora for s in dades["Prof 5"]["substitucions_fetes"]] == ["08:00", "11:30"]
    assert [s.tipus_absencia for s in dades["Prof 7"]["substitucions_fetes"]] == ["ENCADENADA"]


def test_l_informe_per_professor_va_per_ordre_alfabetic_natural(centre):
    # Abans, per text: «Prof 10» abans de «Prof 6», i els accents al final
    from database import get_data_db_session
    from models import Substitucio

    with get_data_db_session(centre) as db:
        for professor in ("Prof 10", "Prof 6", "Àlex", "Zoe"):
            db.add(
                Substitucio(
                    data=date(2026, 4, 20),
                    hora="08:00",
                    professor_absent=professor,
                    grup="1-ESO-A",
                    assignatura="Català",
                    tipus_absencia="ABSENCIA",
                )
            )
        db.commit()
        noms = [p["nom"] for p in services.dades_professors(db, DATA_DIA, DATA_DIA)]

    assert noms == ["Àlex", "Prof 6", "Prof 10", "Zoe"]


def test_l_informe_d_un_professor_sense_res_a_l_interval_ho_diu(client):
    resposta = client.get(
        "/api/informes/professor",
        params={"data_inici": DATA, "data_final": DATA, "professor": "Prof Sense Res"},
    )

    assert resposta.status_code == 404
    assert resposta.json()["detail"] == (
        "Prof Sense Res no té absències ni substitucions fetes entre el 20/04/2026 i el 20/04/2026"
    )


def _absencies_a_les_08_i_a_les_10(centre):
    """Prof 1 falta a les 08:00 (i el cobreix Prof 3) i Prof 2, a les 10:00."""
    from database import get_data_db_session
    from models import Substitucio

    with get_data_db_session(centre) as db:
        for hora, absent, substitut in (("08:00", "Prof 1", "Prof 3"), ("10:00", "Prof 2", "")):
            db.add(
                Substitucio(
                    data=date.fromisoformat(DATA),
                    hora=hora,
                    professor_absent=absent,
                    assignatura="Català",
                    grup="1-ESO-A",
                    substitut=substitut,
                    tipus_absencia="ABSENCIA",
                )
            )
        db.commit()


def test_els_informes_apliquen_el_filtre_per_hores_i_la_capcalera_el_diu(client, centre):
    _absencies_a_les_08_i_a_les_10(centre)
    interval = {"data_inici": DATA, "data_final": DATA}

    direccio = client.get("/api/informes/direccio", params={**interval, "hores": ["8:00"]})
    assert direccio.status_code == 200, direccio.text
    text = _text_pdf(direccio.content)
    assert "Hores: 08:00" in text
    assert "Prof 2" not in text

    professor = client.get("/api/informes/professor", params={**interval, "hores": ["08:00"]})
    assert professor.status_code == 200, professor.text
    text = _text_pdf(professor.content)
    assert "Hores: 08:00" in text
    assert "Prof 2" not in text


def test_sense_hores_triades_la_capcalera_no_en_parla(client, centre):
    _absencies_a_les_08_i_a_les_10(centre)

    direccio = client.get("/api/informes/direccio", params={"data_inici": DATA, "data_final": DATA})

    assert "Hores:" not in _text_pdf(direccio.content)


def test_un_professor_sense_res_a_les_hores_triades_ho_diu(client, centre):
    _absencies_a_les_08_i_a_les_10(centre)

    resposta = client.get(
        "/api/informes/professor",
        params={"data_inici": DATA, "data_final": DATA, "professor": "Prof 2", "hores": ["08:00", "PATI"]},
    )

    assert resposta.status_code == 404
    assert resposta.json()["detail"] == (
        "Prof 2 no té absències ni substitucions fetes entre el 20/04/2026 i el 20/04/2026 a les hores triades"
    )


def test_el_pdf_d_interval_dona_format_als_extrems_i_als_dies(client, centre):
    _prepara(client, "Física", centre)

    resposta = client.get(
        "/api/pdf/vigilancies/interval",
        params={"data_inici": "2026-4-20", "data_final": "2026-4-21", "include_empty_days": "true"},
    )

    assert resposta.status_code == 200, resposta.text
    assert resposta.headers["content-type"] == "application/pdf"
    assert resposta.headers["content-disposition"] == (
        "attachment; filename=vigilancies_interval_2026-04-20_a_2026-04-21_20261104_120000.pdf"
    )
    textos = text_pdf(resposta.content)
    assert any("20/04/2026 - 21/04/2026" in text for text in textos)
    assert [t for t in textos if t.startswith(("Dilluns,", "Dimarts,"))] == [
        r"Dilluns, 20 d\222abril del 2026",
        r"Dimarts, 21 d\222abril del 2026",
    ]


def test_una_vigilancia_a_una_hora_que_l_xml_ja_no_te_surt_al_pdf_al_final(client, centre):
    # Codex V7: el resum la comptava però la taula només recorria les hores de l'XML
    from database import get_data_db_session
    from models import Vigilancia

    with get_data_db_session(centre) as db:
        for hora, aula in (("17:45", "AULA-FORA"), ("10:00", "AULA-DINS")):
            db.add(
                Vigilancia(
                    data=DATA_DIA, hora=hora, tipus="Examen", grups="1-ESO-A", aula=aula, vigilant="", nivell="1-ESO"
                )
            )
        db.commit()
    resp = client.get(f"/api/pdf/vigilancies/{DATA}")
    assert resp.status_code == 200, resp.text[:300]
    text = "\n".join(text_pdf(resp.content))
    assert "AULA-DINS" in text and "AULA-FORA" in text
    assert text.index("AULA-DINS") < text.index("AULA-FORA")


def test_el_filtre_de_nivells_no_deixa_passar_les_cobertures_d_altres_nivells(client, centre):
    # Codex V11: totes les cobertures del dia sortien, encara que la vigilància
    # fos d'un nivell que no s'imprimia (i un dia buit les duia igualment)
    from database import get_data_db_session
    from pdf.generacio import vigilancies_i_substitucions_de_l_interval

    for vigilant, grups, nivell in (("Prof 15", "2-BAT-A", "2-BAT"), ("", "1-ESO-A", "1-ESO")):
        resp = client.post(
            f"/api/vigilancies/{DATA}",
            json={
                "hora": "10:00",
                "tipus": "Examen",
                "grups": grups,
                "aula": "A1",
                "vigilant": vigilant,
                "comentaris": "",
                "nivell": nivell,
            },
        )
        assert resp.status_code == 200, resp.text
    # Prof 15 té classe a les 10:00: vigilar-hi en crea la cobertura
    with get_data_db_session(centre) as db:
        tots = vigilancies_i_substitucions_de_l_interval(db, [DATA_DIA], [], False, True, None)[1]
        nomes_eso = vigilancies_i_substitucions_de_l_interval(db, [DATA_DIA], ["1-ESO"], False, True, False)
        dia_buit = vigilancies_i_substitucions_de_l_interval(db, [DATA_DIA], ["3-ESO"], True, True, False)
    assert [s.professor_absent for s in tots] == ["Prof 15"]
    assert {v.nivell for v in nomes_eso[0]} == {"1-ESO"} and nomes_eso[1] == []
    assert dia_buit[1] == []

    def pdf(nivells):
        params = {"nivells": nivells, "inclou_sense_nivell": False, "include_substitucions": True}
        return "\n".join(text_pdf(client.get(f"/api/pdf/vigilancies/{DATA}", params=params).content))

    # La cobertura és de la classe d'Anglès que deixa Prof 15
    assert "3-ESO-A" in pdf("2-BAT") and "3-ESO-A" not in pdf("1-ESO")


def test_un_dia_que_no_surt_amb_l_xml_illegible_no_impedeix_el_pdf_d_interval(client, centre):
    # Codex V12: es llegia l'horari de tots els dies de l'interval, també dels
    # que no surten al PDF (sense vigilàncies)
    from database import get_data_db_session
    from horari.context import invalidar_horari
    from horari.repositories import XMLVersionRepository
    from models import Vigilancia

    with get_data_db_session(centre) as db:
        XMLVersionRepository.create(db, "xml_history/no_hi_es.xml", date(2026, 4, 1))
        XMLVersionRepository.create(db, "teachers.xml", DATA_DIA)
        XMLVersionRepository.encadena(db)
        db.add(
            Vigilancia(
                data=DATA_DIA, hora="10:00", tipus="Examen", grups="1-ESO-A", aula="A1", vigilant="", nivell="1-ESO"
            )
        )
        db.commit()
    invalidar_horari(centre)
    resp = client.get("/api/pdf/vigilancies/interval", params={"data_inici": "2026-04-17", "data_final": DATA})
    assert resp.status_code == 200, resp.text[:300]


def test_l_interval_de_vigilancies_te_com_a_molt_un_any(client):
    # Codex (revisió 5, I2.10): amb els extrems de les dates, preparava milions de dies
    ruta = "/api/pdf/vigilancies/interval?data_inici=2026-01-01&data_final={}"
    assert client.get(ruta.format("2027-01-01")).json().get("codi") != "interval_vigilancies_massa_llarg"  # 366
    massa = client.get(ruta.format("2027-01-02"))
    assert (massa.status_code, massa.json()["codi"]) == (400, "interval_vigilancies_massa_llarg")


def test_un_nivell_amb_coma_es_un_sol_nivell(client, centre):
    # Codex (revisió 5, I2.8): «nivells=ESO,Avançat» es llegia com dos nivells i el PDF sortia buit
    from database import get_data_db_session
    from models import Vigilancia

    with get_data_db_session(centre) as db:
        db.add(
            Vigilancia(data=DATA_DIA, hora="10:00", tipus="Prova amb coma", grups="", aula="A1", nivell="ESO,Avançat")
        )
        db.commit()
    params = {"nivells[]": "ESO,Avançat", "inclou_sense_nivell": False}
    for ruta in (f"/api/pdf/vigilancies/{DATA}", "/api/pdf/vigilancies/interval"):
        resp = client.get(ruta, params={**params, "data_inici": DATA, "data_final": DATA})
        assert "Prova amb coma" in "".join(text_pdf(resp.content)), ruta


@pytest.mark.parametrize("format_dia", ["hores", "dia"])
def test_una_vigilancia_sense_hora_surt_al_comencament_del_dia(client, centre, format_dia):
    # Codex (revisió 5, I2.3): comptava al resum però no s'imprimia, ni al diari ni a l'interval
    from database import get_data_db_session
    from models import Vigilancia

    with get_data_db_session(centre) as db:
        db.add(Vigilancia(data=DATA_DIA, hora="", tipus="Tot el dia", grups="", aula="A1", nivell="1-ESO"))
        db.add(Vigilancia(data=DATA_DIA, hora="10:00", tipus="Examen", grups="", aula="A2", nivell="1-ESO"))
        db.commit()
    params = {"format": format_dia, "data_inici": DATA, "data_final": DATA}
    for ruta in (f"/api/pdf/vigilancies/{DATA}", "/api/pdf/vigilancies/interval"):
        text = " ".join(text_pdf(client.get(ruta, params=params).content))  # a la taula, en dues línies
        assert "Tot el dia" in text and text.index("Sense hora") < text.index("Tot el dia") < text.index("Examen"), ruta


def test_una_observacio_de_mes_de_500_caracters_dona_422(client):
    # Codex (revisió 5, I2.5): amb més de 618 (lletra 1,35), la fila no cabia en una pàgina i el PDF
    # donava 500; el màxim real és de 180 i la pantalla no en deixa escriure més de 500
    vigilancia = {
        "hora": "10:00",
        "tipus": "Examen",
        "grups": "1-ESO-A",
        "aula": "A1",
        "vigilant": "",
        "nivell": "1-ESO",
    }
    assert client.post(f"/api/vigilancies/{DATA}", json={**vigilancia, "comentaris": "x" * 501}).status_code == 422
    creada = client.post(f"/api/vigilancies/{DATA}", json={**vigilancia, "comentaris": "x" * 500})
    assert creada.status_code == 200, creada.text
    edicio = {"comentaris": "x" * 501, "force": True}
    assert client.put(f"/api/vigilancies/{DATA}/{creada.json()['vigilancia']['id']}", json=edicio).status_code == 422
    assert client.put(f"/api/substitucions/{DATA}/11:30/Prof 15", json={"comentaris": "x" * 501}).status_code == 422


def test_un_bloc_d_hora_mes_alt_que_una_pagina_es_parteix(client, centre):
    # Codex (revisió 5, I2.4): a la taula del dia cada bloc d'hora va sencer a la mateixa pàgina, i
    # amb 28 files a la mateixa hora (lletra 1,35) no hi cabia: 500. Ara es torna a fer amb els blocs
    # partibles; els que hi caben no canvien (arnès de PDF idèntic)
    from database import get_data_db_session
    from models import Vigilancia

    with get_data_db_session(centre) as db:
        for i in range(40):
            db.add(Vigilancia(data=DATA_DIA, hora="09:00", tipus=f"Examen {i}", grups="", aula=f"A{i}", nivell="1-ESO"))
        db.commit()
    resp = client.get(f"/api/pdf/vigilancies/{DATA}", params={"format": "dia", "mida_lletra": 1.35})
    assert resp.status_code == 200, resp.text[:300]
    assert "Examen 39" in "".join(text_pdf(resp.content))


def test_les_cobertures_del_pdf_de_vigilancies_van_en_l_ordre_de_les_vigilancies(centre):
    # Codex (revisió 5, I2.12): sortien en l'ordre de lectura (de desar); ara, en el de la vigilància
    # que cobreixen (el de la pantalla) i, dins de la mateixa, pel grup
    from database import get_data_db_session
    from models import Substitucio
    from pdf.generacio import _substitucions_de_vigilancia
    from vigilancies.files import FilaVigilancia

    with get_data_db_session(centre) as db:
        for absent, grup in (("Prof Zeta", "3-ESO-B"), ("Prof Anna", "1-ESO-B"), ("Prof Anna", "1-ESO-A")):
            db.add(
                Substitucio(
                    data=DATA_DIA, hora="10:00", professor_absent=absent, grup=grup, tipus_absencia="VIGILANCIA"
                )
            )
        db.commit()
        vigilancies = [
            FilaVigilancia(hora="10:00", vigilant="Prof Anna"),
            FilaVigilancia(hora="10:00", vigilant="Prof Zeta"),
        ]
        files = _substitucions_de_vigilancia(db, DATA_DIA, vigilancies)
    assert [(s.professor_absent, s.grup) for s in files] == [
        ("Prof Anna", "1-ESO-A"),
        ("Prof Anna", "1-ESO-B"),
        ("Prof Zeta", "3-ESO-B"),
    ]
