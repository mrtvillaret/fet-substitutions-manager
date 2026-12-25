"""
Purga de dades per interval (/api/dades/purga/...): esborra registres de BD,
PDF exportats i versions d'XML d'un interval de dates, sense tocar res de fora
de l'interval ni de cap altre centre.
"""

from datetime import date
from pathlib import Path

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from suport_api import client_per, crea_app, crea_usuari, entra, nova_institucio
from suport_noms import unic
from suport_xml import amb_versions, dia, professor_que_plega

from auth.dependencies import require_admin
from dades import router as dades
from database import (
    get_data_db_session,
    get_data_dir_for_institucio,
)
from horari import context
from horari.context import get_horari
from horari.repositories import XMLVersionRepository
from models import (
    AbsenciaCoberta,
    GrupAlliberat,
    OrdreGuardiesProfessor,
    Professor,
    QuotaCandidat,
    Substitucio,
    Vigilancia,
    XMLVersion,
)
from rate_limit import limiter

APP = crea_app()
APP.include_router(dades.router, dependencies=[Depends(require_admin)])  # com a main.py

INICI, FINAL = date(2026, 3, 1), date(2026, 3, 31)
TOT = ["substitucions", "vigilancies", "grups_alliberats", "baixes", "planificador"]
INTERVAL = {"data_inici": INICI.isoformat(), "data_final": FINAL.isoformat()}
EXECUTA = {**INTERVAL, "que": TOT, "versions": [1, 2, 3], "confirmar": True}
DINS, ABANS, DESPRES = date(2026, 3, 15), date(2026, 2, 27), date(2026, 4, 2)


@pytest.fixture(autouse=True)
def _limiter_net():
    limiter.reset()
    yield


def _omple(centre):
    """Un registre de cada tipus dins l'interval, abans i després; versions
    d'XML contingudes, que s'estenen fora i l'activa; PDF datats i sense data."""
    with get_data_db_session(centre) as db:
        for d in (DINS, ABANS, DESPRES):
            db.add(Substitucio(data=d, hora="10:00", professor_absent="Prof 1", substitut="Prof 2"))
            db.add(Vigilancia(data=d, hora="10:00", tipus="Examen", grups="1A", aula="A1", nivell="ESO"))
            db.add(GrupAlliberat(data=d, hora="10:00", grups="1A"))
            db.add(QuotaCandidat(data=d, hora="10:00", professor="Prof 2", activitat="Guàrdia", pes=1))
        db.add(AbsenciaCoberta(professor="Prof 3", data_inici=date(2026, 3, 10), data_final=date(2026, 3, 12)))
        db.add(AbsenciaCoberta(professor="Prof 4", data_inici=date(2026, 2, 20), data_final=date(2026, 3, 5)))
        db.add(AbsenciaCoberta(professor="Prof 5", data_inici=date(2026, 4, 10), data_final=date(2026, 4, 20)))
        carpeta = get_data_dir_for_institucio(centre)
        for nom, inici, fi in [
            ("dins.xml", date(2026, 3, 2), date(2026, 3, 20)),
            ("solapa.xml", date(2026, 2, 1), date(2026, 3, 1)),
            ("activa.xml", date(2026, 3, 21), None),
        ]:
            (carpeta / nom).write_text("<fet/>")
            db.add(XMLVersion(path=nom, data_inici=inici, data_fi=fi))
        db.commit()


def _queda(centre):
    with get_data_db_session(centre) as db:
        return {
            "substitucions": sorted(s.data for s in db.query(Substitucio)),
            "vigilancies": sorted(v.data for v in db.query(Vigilancia)),
            "grups_alliberats": sorted(g.data for g in db.query(GrupAlliberat)),
            "quota_candidats": sorted(c.data for c in db.query(QuotaCandidat)),
            "baixes": sorted(b.professor for b in db.query(AbsenciaCoberta)),
            "xml": sorted(v.path for v in db.query(XMLVersion)),
        }


@pytest.fixture
def centre():
    nom_centre = nova_institucio()
    _omple(nom_centre)
    return nom_centre


@pytest.fixture
def admin(centre):
    nom = f"admin_{unic()}"
    crea_usuari(nom, centre, "admin")
    return entra(client_per(APP), nom)


INTACTE = {
    "substitucions": [ABANS, DINS, DESPRES],
    "vigilancies": [ABANS, DINS, DESPRES],
    "grups_alliberats": [ABANS, DINS, DESPRES],
    "quota_candidats": [ABANS, DINS, DESPRES],
    "baixes": ["Prof 3", "Prof 4", "Prof 5"],
    "xml": ["activa.xml", "dins.xml", "solapa.xml"],
}


def test_l_analisi_diu_que_s_esborraria_sense_esborrar_res(admin, centre):
    resp = admin.post("/api/dades/purga/analitzar", json=INTERVAL)
    assert resp.status_code == 200, resp.text
    assert resp.json() == {
        "interval": {"inici": "2026-03-01", "final": "2026-03-31"},
        "bd": {"substitucions": 1, "vigilancies": 1, "grups_alliberats": 1, "baixes": 2},
        "total_bd": 5,
        "baixes": [
            {"professor": "Prof 4", "data_inici": "2026-02-20", "data_final": "2026-03-05", "s_esten_fora": True},
            {"professor": "Prof 3", "data_inici": "2026-03-10", "data_final": "2026-03-12", "s_esten_fora": False},
        ],
        "planificador": {"dates_seleccionades": 0, "ultim_horari": None},
        "xml_versions": [
            {
                "id": id_versio,
                "path": path,
                "data_inici": inici,
                "data_fi": fi,
                "activa": fi is None,
                "s_esten_fora": bloquejat,
                "bloquejat": bloquejat,
            }
            for id_versio, path, inici, fi, bloquejat in [
                (2, "solapa.xml", "2026-02-01", "2026-03-01", True),
                (1, "dins.xml", "2026-03-02", "2026-03-20", False),
                (3, "activa.xml", "2026-03-21", None, True),
            ]
        ],
    }
    assert _queda(centre) == INTACTE


def test_sense_confirmar_no_s_esborra_res(admin, centre):
    assert admin.post("/api/dades/purga/executar", json={**INTERVAL, "que": TOT, "versions": []}).status_code == 400
    # Sense dir què s'esborra (p. ex. una pantalla antiga), tampoc
    assert admin.post("/api/dades/purga/executar", json={**INTERVAL, "confirmar": True}).status_code == 422
    assert admin.post("/api/dades/purga/executar", json={**EXECUTA, "confirmar": False}).status_code == 400
    assert _queda(centre) == INTACTE


def test_esborra_el_de_dins_l_interval_i_res_mes_ni_d_un_altre_centre(admin, centre):
    altre = nova_institucio()
    _omple(altre)
    resp = admin.post("/api/dades/purga/executar", json=EXECUTA)
    assert resp.status_code == 200, resp.text
    informe = resp.json()
    assert informe["total_bd"] == 5 and informe["errors"] == []
    assert informe["interval"] == {"inici": "2026-03-01", "final": "2026-03-31"}
    assert informe["xml_esborrats"] == [{"id": 1, "data_inici": "2026-03-02", "data_fi": "2026-03-20"}]
    assert _queda(centre) == {
        "substitucions": [ABANS, DESPRES],
        "vigilancies": [ABANS, DESPRES],
        "grups_alliberats": [ABANS, DESPRES],
        # Els candidats de la quota surten de les substitucions: s'esborren amb elles, sense comptar-los
        "quota_candidats": [ABANS, DESPRES],
        # Les baixes que toquen l'interval s'esborren senceres, també la part de fora
        "baixes": ["Prof 5"],
        "xml": ["activa.xml", "solapa.xml"],
    }
    carpeta = get_data_dir_for_institucio(centre)
    assert not (carpeta / "dins.xml").exists()
    assert (carpeta / "solapa.xml").exists() and (carpeta / "activa.xml").exists()
    assert not (carpeta / "exports").exists()  # la purga ja no crea la carpeta antiga
    assert _queda(altre) == INTACTE


@pytest.mark.parametrize(
    "que, versions, canvia",
    [
        (["substitucions"], [], {"substitucions": [ABANS, DESPRES], "quota_candidats": [ABANS, DESPRES]}),
        (["vigilancies"], [], {"vigilancies": [ABANS, DESPRES]}),
        (["baixes"], [], {"baixes": ["Prof 5"]}),
        ([], [1], {"xml": ["activa.xml", "solapa.xml"]}),
        ([], [2, 3], {}),  # bloquejades: no es toquen encara que es demanin
        (["planificador"], [], {}),
    ],
)
def test_nomes_s_esborra_el_que_s_ha_triat(admin, centre, que, versions, canvia):
    resp = admin.post("/api/dades/purga/executar", json={**EXECUTA, "que": que, "versions": versions})
    assert resp.status_code == 200, resp.text
    assert _queda(centre) == {**INTACTE, **canvia}


def test_les_restes_son_els_noms_i_els_fitxers_que_no_son_enlloc(admin, centre):
    assert admin.get("/api/dades/restes").status_code == 200  # la primera petició del dia ja els treu sola
    carpeta = get_data_dir_for_institucio(centre)
    (carpeta / "xml_history").mkdir(exist_ok=True)
    for nom in ("xml_history/vell.xml", "xml_history/altre.xml", ".pujada_x.xml"):
        (carpeta / nom).write_text('<fet><Teacher name="Prof 30"/></fet>')
    with get_data_db_session(centre) as db:
        db.add_all(Professor(nom=nom, actiu=False) for nom in ("Prof 1", "Prof 30", "Prof 31"))
        db.commit()
    cos = admin.get("/api/dades/restes").json()
    assert cos["docents"] == ["Prof 30", "Prof 31"]
    assert [(f["path"], f["docents"]) for f in cos["fitxers"]] == [
        ("xml_history/altre.xml", 1),
        ("xml_history/vell.xml", 1),
    ]
    # Ni un docent amb registres, ni el fitxer d'una versió, ni res de fora de la carpeta
    demanat = {
        "docents": ["Prof 1", "Prof 30"],
        "fitxers": ["xml_history/vell.xml", "activa.xml", "../auth.db", ".pujada_x.xml"],
    }
    assert admin.post("/api/dades/restes/esborra", json=demanat).json() == {"docents": 1, "fitxers": 1}
    assert sorted(_actius(centre)) == ["Prof 1", "Prof 31"]
    assert (carpeta / "activa.xml").exists() and (carpeta / ".pujada_x.xml").exists()
    assert [f.name for f in (carpeta / "xml_history").iterdir()] == ["altre.xml"]


def test_un_fitxer_compartit_amb_una_versio_que_es_queda_no_s_esborra(admin, centre):
    with get_data_db_session(centre) as db:
        db.query(XMLVersion).filter(XMLVersion.path == "dins.xml").update({XMLVersion.path: "activa.xml"})
        db.commit()
    assert admin.post("/api/dades/purga/executar", json=EXECUTA).status_code == 200
    assert (get_data_dir_for_institucio(centre) / "activa.xml").exists()
    assert _queda(centre)["xml"] == ["activa.xml", "solapa.xml"]


def test_no_esborra_un_xml_de_fora_de_la_carpeta_del_centre(admin, centre):
    altre = nova_institucio()
    fitxer = get_data_dir_for_institucio(altre) / "teachers.xml"
    fitxer.write_text("<fet/>")
    with get_data_db_session(centre) as db:
        db.query(XMLVersion).filter(XMLVersion.path == "dins.xml").update({XMLVersion.path: str(fitxer)})
        db.commit()
    resp = admin.post("/api/dades/purga/executar", json=EXECUTA)
    assert resp.status_code == 200
    assert fitxer.exists()


def test_un_interval_al_reves_dona_400(admin, centre):
    al_reves = {"data_inici": FINAL.isoformat(), "data_final": INICI.isoformat()}
    assert admin.post("/api/dades/purga/analitzar", json=al_reves).status_code == 400
    assert admin.post("/api/dades/purga/executar", json={**EXECUTA, **al_reves}).status_code == 400
    assert _queda(centre) == INTACTE


# ------------------------------------------------ baixes i planificador


def test_l_analisi_detalla_les_baixes_i_avisa_de_les_que_surten_de_l_interval(admin):
    m = admin.post("/api/dades/purga/analitzar", json=INTERVAL).json()
    assert m["baixes"] == [
        {"professor": "Prof 4", "data_inici": "2026-02-20", "data_final": "2026-03-05", "s_esten_fora": True},
        {"professor": "Prof 3", "data_inici": "2026-03-10", "data_final": "2026-03-12", "s_esten_fora": False},
    ]


def _planificador(centre, dates, dies_horari, desat="2026-03-20T10:00:00"):
    import json

    from configuracio.repositories import ConfiguracioRepository

    with get_data_db_session(centre) as db:
        ConfiguracioRepository.set(db, "scheduler_selected_dates", json.dumps(dates), tipus="json")
        ConfiguracioRepository.set(
            db,
            "scheduler_ultim_resultat",
            json.dumps(
                {
                    "desat": desat,
                    "resultat": {"dies_utilitzar": ["Dilluns"], "horari": {"dies": dies_horari, "metadata": {}}},
                }
            ),
            tipus="json",
        )
        db.commit()


def _config_planificador(centre):
    import json

    from configuracio.repositories import ConfiguracioRepository

    with get_data_db_session(centre) as db:
        dates = ConfiguracioRepository.get(db, "scheduler_selected_dates")
        return json.loads(dates) if dates else None, ConfiguracioRepository.get(db, "scheduler_ultim_resultat")


def test_esborra_les_dates_i_l_ultim_horari_del_planificador_de_l_interval(admin, centre):
    _planificador(
        centre,
        ["2026-02-27", "2026-03-16", "2026-03-17", "2026-04-02"],
        [
            {"dia": "Dilluns", "data": "2026-03-16", "sessions": []},
            {"dia": "Dimarts", "data": "2026-03-17", "sessions": []},
        ],
    )
    m = admin.post("/api/dades/purga/analitzar", json=INTERVAL).json()["planificador"]
    assert m == {
        "dates_seleccionades": 2,
        "ultim_horari": {"desat": "2026-03-20T10:00:00", "dates": ["2026-03-16", "2026-03-17"], "s_esten_fora": False},
    }

    informe = admin.post("/api/dades/purga/executar", json=EXECUTA).json()
    assert informe["planificador"] == {"dates_tretes": 2, "ultim_horari_esborrat": True}
    assert _config_planificador(centre) == (["2026-02-27", "2026-04-02"], None)


def test_un_ultim_horari_que_toca_l_interval_s_esborra_sencer_i_s_avisa(admin, centre):
    _planificador(
        centre,
        [],
        [
            {"dia": "Dimarts", "data": "2026-03-31", "sessions": []},
            {"dia": "Dimecres", "data": "2026-04-01", "sessions": []},
        ],
    )
    ultim = admin.post("/api/dades/purga/analitzar", json=INTERVAL).json()["planificador"]["ultim_horari"]
    assert ultim["s_esten_fora"] is True
    admin.post("/api/dades/purga/executar", json=EXECUTA)
    assert _config_planificador(centre)[1] is None


def test_un_ultim_horari_de_fora_de_l_interval_es_conserva(admin, centre):
    _planificador(centre, ["2026-04-20"], [{"dia": "Dilluns", "data": "2026-04-20", "sessions": []}])
    m = admin.post("/api/dades/purga/analitzar", json=INTERVAL).json()["planificador"]
    assert m == {"dates_seleccionades": 0, "ultim_horari": None}
    informe = admin.post("/api/dades/purga/executar", json=EXECUTA).json()
    assert informe["planificador"] == {"dates_tretes": 0, "ultim_horari_esborrat": False}
    dates, ultim = _config_planificador(centre)
    assert dates == ["2026-04-20"] and ultim is not None


def test_si_falla_abans_del_commit_no_s_esborra_cap_fitxer(centre, monkeypatch):
    # Abans, els fitxers s'esborraven abans del commit: si la BD fallava, les
    # versions i les files hi eren, però els fitxers ja no
    nom = f"admin_{unic()}"
    crea_usuari(nom, centre, "admin")
    client = entra(TestClient(APP, base_url="https://testserver", raise_server_exceptions=False), nom)

    def falla(_db):
        raise RuntimeError("error simulat abans del commit")

    monkeypatch.setattr(XMLVersionRepository, "encadena", falla)

    assert client.post("/api/dades/purga/executar", json=EXECUTA).status_code == 500
    assert _queda(centre) == INTACTE
    assert (get_data_dir_for_institucio(centre) / "dins.xml").exists()


def test_els_errors_no_porten_el_text_de_l_excepcio(admin, centre, monkeypatch, caplog):
    # Abans hi anava str(e), que pot portar camins del servidor
    from dades import services

    def carpeta_que_falla(_institucio):
        raise OSError("/ruta/secreta/del/servidor")

    monkeypatch.setattr(services, "get_data_dir_for_institucio", carpeta_que_falla)

    informe = admin.post("/api/dades/purga/executar", json=EXECUTA).json()

    assert informe["errors"] == ["No s'han pogut resoldre les carpetes de la institució"]
    assert "/ruta/secreta" in caplog.text  # el detall, al registre


def test_un_fitxer_que_no_es_pot_esborrar_no_diu_el_cami(admin, centre, monkeypatch, caplog):
    def unlink_que_falla(self, *args, **kwargs):
        raise PermissionError(13, "Permission denied", str(self))

    monkeypatch.setattr(Path, "unlink", unlink_que_falla)

    informe = admin.post("/api/dades/purga/executar", json=EXECUTA).json()

    assert informe["errors"] == [
        "XML dins.xml: no s'ha pogut esborrar",
    ]
    assert not any(str(get_data_dir_for_institucio(centre)) in e for e in informe["errors"])
    assert "Permission denied" in caplog.text


def test_purgar_una_versio_d_xml_buida_la_memoria_cau():
    """Com en esborrar una versió: l'horari de la versió purgada ja no és a la
    memòria cau i l'anterior s'allarga fins a la següent."""
    # futur.xml no té el primer professor
    centre = amb_versions(
        ("actual.xml", dia(-90), dia(0)), ("futur.xml", dia(1), dia(10)), ("actual.xml", dia(11), None)
    )
    nom = f"admin_{unic()}"
    crea_usuari(nom, centre, "admin")
    client = entra(client_per(APP), nom)
    plega = professor_que_plega()
    abans = get_horari(centre, data_iso=dia(5))
    assert plega not in abans.professors
    clau_purgada = next(k for k in context._horari if k.startswith(f"{centre}:") and k.endswith("futur.xml"))

    interval = {"data_inici": dia(1).isoformat(), "data_final": dia(10).isoformat()}
    resp = client.post("/api/dades/purga/executar", json={**EXECUTA, **interval})
    assert resp.status_code == 200, resp.text
    assert [v["data_inici"] for v in resp.json()["xml_esborrats"]] == [dia(1).isoformat()]

    assert _actius(centre)[plega] is True
    assert clau_purgada not in context._horari
    despres = get_horari(centre, data_iso=dia(5))
    assert despres is not abans and plega in despres.professors


def test_la_purga_treu_els_docents_que_no_quedarien_enlloc(admin, centre):
    """Un horari pujat per error deixava els seus docents a la llista d'inactius per sempre."""
    dins, horari, enlloc = "Prof 6", "Prof 7", "Prof 8"  # només dins l'interval, només a un XML, a cap lloc
    (get_data_dir_for_institucio(centre) / "activa.xml").write_text(f'<fet><Teacher name=" {horari}"/></fet>')
    (get_data_dir_for_institucio(centre) / "dins.xml").write_text(f'<fet><Teacher name="{enlloc}"/></fet>')
    with get_data_db_session(centre) as db:
        db.add(Substitucio(data=DINS, hora="11:30", professor_absent=dins))
        db.add_all(Professor(nom=nom, actiu=False) for nom in ("Prof 1", "Prof 2", "Prof 4", dins, horari, enlloc))
        db.add(OrdreGuardiesProfessor(professor=enlloc, surt=False))
        db.commit()
    informe = admin.post("/api/dades/purga/executar", json=EXECUTA).json()
    # Prof 4 només té una absència coberta que toca l'interval: s'esborra sencera
    assert informe["docents_esborrats"] == ["Prof 4", dins, enlloc]
    assert sorted(_actius(centre)) == ["Prof 1", "Prof 2", horari]
    with get_data_db_session(centre) as db:
        assert db.query(OrdreGuardiesProfessor).count() == 0


def test_la_versio_d_xml_d_avui_no_s_esborra_encara_que_l_interval_la_contingui():
    # Codex (revisió 5, I1.2): amb una versió posterior ja programada, la d'avui té
    # data de fi; si l'interval la contenia, s'esborrava i avui passava a la següent
    centre = amb_versions(("actual.xml", dia(-90), dia(10)), ("futur.xml", dia(11), None))
    nom = f"admin_{unic()}"
    crea_usuari(nom, centre, "admin")
    client = entra(client_per(APP), nom)
    interval = {"data_inici": dia(-90).isoformat(), "data_final": dia(10).isoformat()}
    versions = client.post("/api/dades/purga/analitzar", json=interval).json()["xml_versions"]
    assert [(v["data_inici"], v["activa"], v["bloquejat"]) for v in versions] == [(dia(-90).isoformat(), True, True)]
    resp = client.post("/api/dades/purga/executar", json={**EXECUTA, **interval})
    assert resp.status_code == 200 and resp.json()["xml_esborrats"] == []
    assert get_horari(centre, data_iso=dia(0)).professors[0] == professor_que_plega()


def _actius(centre):
    with get_data_db_session(centre) as db:
        return {p.nom: p.actiu for p in db.query(Professor)}


def test_informe_de_purga_normalitza_dates_d_un_horari_antic(admin, centre):
    _planificador(
        centre,
        ["ahir", "2026-03-16T00:00:00", "2026-04-02"],
        [{"data": "2026-03-16T12:00:00"}, {"data": "ahir"}, {"data": "2026-04-02"}],
        desat=None,
    )

    resposta = admin.post("/api/dades/purga/analitzar", json=INTERVAL)
    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["planificador"] == {
        "dates_seleccionades": 1,
        "ultim_horari": {"desat": None, "dates": ["2026-03-16", "2026-04-02"], "s_esten_fora": True},
    }
