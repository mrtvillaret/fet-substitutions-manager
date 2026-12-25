"""
Les dades d'un docent (/api/dades/professors): què n'hi ha, reanomenar-lo
(anonimitzar) i esborrar-lo del tot, a totes les taules on surt el nom. Només
admins i només docents que no són a l'horari d'avui ni a cap de futur.
"""

import json
from datetime import date, timedelta

import pytest
from fastapi import Depends
from suport_api import client_per, crea_app, crea_usuari, entra, nova_institucio
from suport_noms import unic
from suport_rellotge import AVUI

from auth.dependencies import require_admin
from configuracio.repositories import ConfiguracioRepository
from dades import router as dades
from database import get_data_db_session, get_data_dir_for_institucio
from models import (
    AbsenciaCoberta,
    AlliberamentPeriode,
    ConfiguracioExamen,
    ExamCostProfessor,
    ExamRestriccio,
    OrdreGuardiesProfessor,
    Professor,
    PropostaDescartada,
    QuotaCandidat,
    Substitucio,
    Vigilancia,
    XMLVersion,
)
from rate_limit import limiter

APP = crea_app()
APP.include_router(dades.router, dependencies=[Depends(require_admin)])  # com a main.py
URL = "/api/dades/professors/reanomena"
DIA = date(2026, 3, 2)


@pytest.fixture
def centre():
    limiter.reset()
    centre = nova_institucio()
    with get_data_db_session(centre) as db:
        db.add_all(
            [
                Professor(nom="Prof Antic", actiu=False),
                Professor(nom="Prof Actiu", actiu=True),
                # Codex (revisió 5, I1.8): la preferència de l'Ordre de guàrdies guardava el nom
                OrdreGuardiesProfessor(professor="Prof Antic", surt=False),
                OrdreGuardiesProfessor(professor="Prof Actiu", surt=False),
                # Codex (revisió 6, R2): aquestes tres taules també guardaven el nom
                ConfiguracioExamen(assignatura="Mates", grup="1A", titular="Prof Antic"),
                PropostaDescartada(assignatura="Mates", grup="1B", titular="Prof Antic"),
                AlliberamentPeriode(
                    tipus="professor", clau="Prof Antic", dia_setmana="Dilluns", hora="08:00", des_de=DIA
                ),
                AlliberamentPeriode(
                    tipus="activitat", clau="Prof Antic", dia_setmana="Dilluns", hora="08:00", des_de=DIA
                ),
                QuotaCandidat(data=DIA, hora="09:00", professor="Prof Antic", activitat="Guàrdia", pes=1),
                QuotaCandidat(data=DIA, hora="09:00", professor="Prof Actiu", activitat="Guàrdia", pes=1),
                Substitucio(data=DIA, hora="08:00", professor_absent="Prof Antic", substitut="Prof Actiu"),
                Substitucio(data=DIA, hora="09:00", professor_absent="Prof Actiu", substitut="Prof Antic"),
                Substitucio(data=DIA, hora="10:00", professor_absent="Prof Actiu", substitut="Prof Antic"),
                Vigilancia(
                    data=DIA,
                    hora="08:00",
                    tipus="Examen",
                    grups="1-ESO-A",
                    aula="A1",
                    nivell="1-ESO",
                    vigilant="Prof Antic",
                ),
                # Les preferències del planificador també el desen, una com a text JSON
                ExamRestriccio(tipus="professors_limit_dies_especifics", clau="Prof Antic", configuracio="2"),
                ExamRestriccio(tipus="professors_horari_estricte", configuracio='"Prof Antic"'),
                ExamRestriccio(tipus="professors_horari_estricte", configuracio='"Prof Actiu"'),
            ]
        )
        (get_data_dir_for_institucio(centre) / "avui.xml").write_text('<fet><Teacher name="Prof Actiu"/></fet>')
        db.add(XMLVersion(path="avui.xml", data_inici=DIA))
        ConfiguracioRepository.set(db, "scheduler_ultim_resultat", '{"avis": "Prof Antic: ve abans"}', "json")
        db.commit()
    return centre


def _client(centre):
    nom = f"admin_{unic()}"
    crea_usuari(nom, centre, "admin")
    return entra(client_per(APP), nom)


def test_el_nom_canvia_a_totes_les_taules(centre):
    resposta = _client(centre).post(URL, json={"nom_actual": " Prof Antic ", "nom_nou": "Anònim 1"})

    assert resposta.json() == {
        "ok": True,
        "counts": {
            "substitucions_absent": 1,
            "substitucions_substitut": 2,
            "vigilancies": 1,
            "baixes": 0,
            "costos_examens": 0,
            "examens_titular": 1,
            "propostes_descartades": 1,
            "alliberaments": 1,
            "limits_examens": 1,
            "horari_estricte": 1,
            "quota_candidats": 1,
            "ultim_horari": 1,  # l'últim horari del planificador s'esborra sencer
            "ordre_guardies": 1,
            "professor": 1,
        },
        "total": 13,
    }
    with get_data_db_session(centre) as db:
        assert {p.nom for p in db.query(Professor)} == {"Anònim 1", "Prof Actiu"}
        assert sorted((s.professor_absent, s.substitut) for s in db.query(Substitucio)) == [
            ("Anònim 1", "Prof Actiu"),
            ("Prof Actiu", "Anònim 1"),
            ("Prof Actiu", "Anònim 1"),
        ]
        assert [v.vigilant for v in db.query(Vigilancia)] == ["Anònim 1"]
        # Ja no és a l'horari: la preferència no serveix i s'esborra amb el nom
        assert [o.professor for o in db.query(OrdreGuardiesProfessor)] == ["Prof Actiu"]
        assert [c.titular for c in db.query(ConfiguracioExamen)] == ["Anònim 1"]
        assert sorted(c.professor for c in db.query(QuotaCandidat)) == ["Anònim 1", "Prof Actiu"]
        assert [d.titular for d in db.query(PropostaDescartada)] == ["Anònim 1"]
        # Només els alliberaments de professor: una activitat amb el mateix text no és el professor
        assert sorted((a.tipus, a.clau) for a in db.query(AlliberamentPeriode)) == [
            ("activitat", "Prof Antic"),
            ("professor", "Anònim 1"),
        ]


@pytest.mark.parametrize(
    "cos, missatge",
    [
        ({"nom_actual": "Prof Actiu", "nom_nou": "X"}, "«Prof Actiu» és a l'horari d'avui o a un de futur"),
        ({"nom_actual": "Prof Antic", "nom_nou": "Prof Actiu"}, "Ja existeix un professor amb el nom «Prof Actiu»."),
        ({"nom_actual": "No hi és", "nom_nou": "X"}, "No existeix cap professor amb el nom «No hi és»."),
        ({"nom_actual": "Prof Antic", "nom_nou": " "}, "Cal indicar el nom actual i el nom nou."),
    ],
)
def test_els_casos_no_valids_donen_400_i_no_canvien_res(centre, cos, missatge):
    resposta = _client(centre).post(URL, json=cos)

    assert resposta.status_code == 400
    assert resposta.json()["detail"].startswith(missatge)
    with get_data_db_session(centre) as db:
        assert {p.nom for p in db.query(Professor)} == {"Prof Antic", "Prof Actiu"}


def test_un_nom_nou_amb_un_caracter_no_valid_dona_422_i_no_canvia_res(centre):
    # Codex (revisió 5, I1.11): un substitut Unicode sol al nom nou donava un 500
    cos = b'{"nom_actual": "Prof Antic", "nom_nou": "An\\ud800"}'  # JSON vàlid amb un substitut sol
    resposta = _client(centre).post(URL, content=cos, headers={"Content-Type": "application/json"})
    assert resposta.status_code == 422
    with get_data_db_session(centre) as db:
        assert {p.nom for p in db.query(Professor)} == {"Prof Antic", "Prof Actiu"}


def _antic(client):
    return next(p for p in client.get("/api/dades/professors").json()["professors"] if p["nom"] == "Prof Antic")


def test_es_veu_que_hi_ha_de_cada_docent_i_per_que_no_es_pot_tocar(centre):
    futur = AVUI + timedelta(days=30)
    with get_data_db_session(centre) as db:
        carpeta = get_data_dir_for_institucio(centre)
        (carpeta / "futur.xml").write_text('<fet><Teacher name="Prof Futur"/><Teacher name="Prof Actiu"/></fet>')
        (carpeta / "vell.xml").write_text('<fet><Teacher name="Prof Antic"/></fet>')
        db.add(XMLVersion(path="futur.xml", data_inici=futur))
        db.add(XMLVersion(path="vell.xml", data_inici=date(2025, 9, 1), data_fi=date(2026, 3, 1)))
        db.add(Professor(nom="Prof Futur", actiu=False))
        db.commit()
    client = _client(centre)
    professors = client.get("/api/dades/professors").json()["professors"]
    # Primer els que es poden tocar
    assert [(p["nom"], p["horari"], p["des_de"]) for p in professors] == [
        ("Prof Antic", None, None),
        ("Prof Actiu", "avui", None),
        ("Prof Futur", "futur", futur.isoformat()),
    ]
    antic = professors[0]
    assert antic["registres"] == {
        "substitucions_absent": 1,
        "substitucions_substitut": 2,
        "vigilancies": 1,
        "examens_titular": 1,
        "propostes_descartades": 1,
        "alliberaments": 1,
        "limits_examens": 1,
        "horari_estricte": 1,
        "quota_candidats": 1,
        "ultim_horari": 1,
    }
    assert (antic["inici"], antic["final"], antic["horaris"]) == ("2026-03-02", "2026-03-02", ["2025-09-01"])
    # Si l'horari futur no es pot llegir, no se sap qui hi és: ningú
    (carpeta / "futur.xml").write_text("<fet>")
    assert {p["horari"] for p in client.get("/api/dades/professors").json()["professors"]} == {"illegible"}
    assert client.post("/api/dades/professors/esborra", json={"noms": ["Prof Antic"]}).status_code == 400


def test_esborrar_un_docent_no_en_deixa_el_nom_i_conserva_la_feina_dels_altres(centre):
    with get_data_db_session(centre) as db:
        db.add_all(
            [
                AbsenciaCoberta(professor="Prof Antic", data_inici=DIA, data_final=DIA),
                ExamCostProfessor(professor="Prof Antic", tipus="substitucio", pes=1),
                # Prof Actiu deixava la guàrdia per cobrir Prof Antic: sense l'absència, l'encadenada no cal
                Substitucio(
                    data=DIA, hora="08:00", professor_absent="Prof Actiu", tipus_absencia="ENCADENADA", substitut=""
                ),
                QuotaCandidat(data=DIA, hora="08:00", professor="Prof Actiu", activitat="Guàrdia", pes=1),
            ]
        )
        db.commit()
    client = _client(centre)
    resposta = client.post("/api/dades/professors/esborra", json={"noms": ["Prof Antic", "Prof Actiu"]})
    assert resposta.status_code == 400 and _antic(client)["registres"]["substitucions_substitut"] == 2  # tots o cap

    resposta = client.post("/api/dades/professors/esborra", json={"noms": ["Prof Antic"]})
    assert resposta.json() == {"docents": ["Prof Antic"], "files": 14}
    with get_data_db_session(centre) as db:
        assert [(s.professor_absent, s.hora, s.substitut) for s in db.query(Substitucio)] == [
            ("Prof Actiu", "09:00", ""),
            ("Prof Actiu", "10:00", ""),
        ]
        assert [v.vigilant for v in db.query(Vigilancia)] == [""]
        assert [c.titular for c in db.query(ConfiguracioExamen)] == [""]
        assert db.query(QuotaCandidat).count() == 0  # cap hora no té ja cap fila coberta
        # Cap text de la base no porta el nom, llevat de l'activitat que es diu igual
        bolcat = [linia for linia in db.connection().connection.iterdump() if "Prof Antic" in linia]
        assert len(bolcat) == 1 and "'activitat'" in bolcat[0]


def test_un_docent_que_no_surt_al_gestor_marxa_de_la_llista_quan_ja_no_es_enlloc(centre):
    with get_data_db_session(centre) as db:
        ConfiguracioRepository.set(db, "docents_fora", json.dumps(["Prof Antic", "Prof Fora"]), "json")
        (get_data_dir_for_institucio(centre) / "avui.xml").write_text(
            '<fet><Teacher name="Prof Actiu"/><Teacher name="Prof Fora"/></fet>'
        )
        db.commit()
    assert _client(centre).post(URL, json={"nom_actual": "Prof Antic", "nom_nou": "Anònim 1"}).status_code == 200
    with get_data_db_session(centre) as db:
        assert ConfiguracioRepository.docents_fora(db) == ["Prof Fora"]  # encara és a un horari


def test_esborrar_un_docent_que_no_surt_al_gestor_no_l_hi_torna_a_posar(centre):
    """És a l'horari d'avui, però desmarcat a «Docents del gestor»: se'n treuen les dades i continua fora."""
    with get_data_db_session(centre) as db:
        ConfiguracioRepository.set(db, "docents_fora", json.dumps(["Prof Antic"]), "json")
        (get_data_dir_for_institucio(centre) / "avui.xml").write_text(
            '<fet><Teacher name="Prof Actiu"/><Teacher name="Prof Antic"/></fet>'
        )
        db.commit()
    assert _client(centre).post("/api/dades/professors/esborra", json={"noms": ["Prof Antic"]}).status_code == 200
    with get_data_db_session(centre) as db:
        assert ConfiguracioRepository.docents_fora(db) == ["Prof Antic"]
        assert [p.nom for p in db.query(Professor)] == ["Prof Actiu"]
