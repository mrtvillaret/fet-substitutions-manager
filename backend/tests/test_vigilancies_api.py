"""
Tests de les rutes de vigilàncies (routes/vigilancies.py) a través de l'API.

Descriuen el comportament actual del programa (characterization tests), no
una especificació: si algun comportament es canvia a propòsit, cal actualitzar
el test corresponent.

Treballen sobre una institució temporal amb l'horari d'exemple i les
prioritats mínimes de suport_api. Dilluns 20/04/2026 a les 10:00:
  Prof 3, Prof 21, Prof 28   fan guàrdia (sense grup)
  Prof 15                    Anglès amb 3-ESO-A
  Prof 1                     E.F. amb 3-ESO-C
  Prof 48                    Filosofia amb 1-BAT-A
"""

from datetime import date

import pytest
from suport_api import client_per, crea_app, crea_usuari, entra, nova_institucio
from suport_noms import unic

from database import get_data_db_session
from grups.repositories import GrupsAlliberatsRepository
from models import ConfiguracioExamen, Vigilancia
from rate_limit import limiter
from substitucions import router as substitucions
from substitucions.repositories import SubstitucioRepository
from vigilancies import services
from vigilancies.router import router as vigilancies_router

APP = crea_app(vigilancies_router, substitucions.router)
DATA = "2026-04-20"  # dilluns
URL = f"/api/vigilancies/{DATA}"
URL_SUBS = f"/api/substitucions/{DATA}"


@pytest.fixture(autouse=True)
def _limiter_net():
    limiter.reset()
    yield


def _admin_de(institucio):
    nom = f"admin_{unic()}"
    crea_usuari(nom, institucio, "admin")
    return entra(client_per(APP), nom)


@pytest.fixture
def centre():
    return nova_institucio(amb_xml=True)


@pytest.fixture
def client(centre):
    return _admin_de(centre)


def _crea(client, vigilant="", hora="10:00", grups="2-BAT-A", tipus="Anglès", nivell="2-BAT"):
    resp = client.post(
        URL,
        json={
            "hora": hora,
            "tipus": tipus,
            "grups": grups,
            "aula": "A1",
            "vigilant": vigilant,
            "comentaris": "",
            "nivell": nivell,
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["vigilancia"]


def _vigilancies(client):
    resp = client.get(URL)
    assert resp.status_code == 200, resp.text
    return resp.json()


def _vigilants(client):
    return {v["grups"]: v["vigilant"] for v in _vigilancies(client)}


def _subs(client):
    files = client.get(URL_SUBS, params={"include_all": True}).json()
    return {(s["hora"], s["professor_absent"], s["assignatura"], s["tipus_absencia"]): s["substitut"] for s in files}


def _absent(client, professor, hores=("10:00",)):
    resp = client.put(f"{URL_SUBS}/absencies/{professor}", json={"hores_absencia": list(hores), "updated_at_map": {}})
    assert resp.status_code == 200, resp.text


def _disponibles(client, hora="10:00", **params):
    resp = client.get(f"{URL}/{hora}/disponibles", params=params)
    assert resp.status_code == 200, resp.text
    return {d["value"]: d for d in resp.json()}


# ------------------------------------------------------------------ accés


def test_cada_institucio_nomes_veu_les_seves_vigilancies(client):
    _crea(client, "Prof 21")
    altre = _admin_de(nova_institucio(amb_xml=True))
    assert altre.get(URL).json() == []


# -------------------------------------------------------------- config


def test_config_treu_professors_i_hores_de_l_horari(client):
    resp = client.get("/api/vigilancies/config")
    assert resp.status_code == 200
    cfg = resp.json()
    assert "Prof 15" in cfg["professors"]
    assert cfg["hores"][:3] == ["08:00", "09:00", "10:00"]
    assert cfg["tipus_examens"][0] == "VIGILÀNCIA"
    # Sense nivells configurats, cap (abans, una llista fixa amb GENERAL): la
    # pantalla diu que es configuren a Configuració d'exàmens
    assert cfg["nivells"] == []


def test_vigilancies_no_te_codis_de_nivell_escrits_al_codi():
    # Els nivells són els de la configuració de cada centre
    from pathlib import Path

    codi = "".join(p.read_text(encoding="utf-8") for p in (Path(__file__).parents[1] / "vigilancies").glob("*.py"))
    assert "GENERAL" not in codi and "RECERCA" not in codi


def test_config_inclou_els_tipus_d_examen_ja_usats(client):
    _crea(client, tipus="Història")
    assert client.get("/api/vigilancies/config").json()["tipus_examens"] == ["VIGILÀNCIA", "Història"]


def test_config_tipus_de_cada_nivell_amb_vigilancia_primer(client, centre):
    """Els tipus del desplegable de cada nivell: les seves assignatures o, si no en
    té, els tipus ja usats; sempre amb VIGILÀNCIA primer (la pantalla no hi afegeix res)."""
    from models import Assignatura, Nivell

    _crea(client, tipus="Història")
    with get_data_db_session(centre) as db:
        amb, sense = Nivell(codi="1-ESO", nom="1-ESO", ordre=0), Nivell(codi="2-ESO", nom="2-ESO", ordre=1)
        db.add_all([amb, sense])
        db.flush()
        db.add_all(
            [Assignatura(nom="Català", nivell_id=amb.id, ordre=0), Assignatura(nom="", nivell_id=amb.id, ordre=1)]
        )
        db.commit()
    cfg = client.get("/api/vigilancies/config").json()
    assert cfg["tipus_per_nivell"] == {"1-ESO": ["VIGILÀNCIA", "Català"], "2-ESO": ["VIGILÀNCIA", "Història"]}


# ----------------------------------------------------------------- CRUD


def test_crear_i_llistar_amb_el_mateix_id(client):
    creada = _crea(client, "Prof 21")
    assert (creada["hora"], creada["vigilant"], creada["nivell"]) == ("10:00", "Prof 21", "2-BAT")
    [vig] = _vigilancies(client)
    assert (vig["hora"], vig["grups"], vig["vigilant"]) == ("10:00", "2-BAT-A", "Prof 21")
    assert creada["id"] == vig["id"] == str(vig["db_id"])


@pytest.mark.parametrize("nivell", [None, "", "   "], ids=["omes", "buit", "espais"])
def test_crear_sense_nivell_dona_un_error_clar(client, nivell):
    cos = {
        "hora": "10:00",
        "tipus": "Anglès",
        "grups": "2-BAT-A",
        "aula": "A1",
        "vigilant": "",
        "comentaris": "",
    }
    if nivell is not None:
        cos["nivell"] = nivell

    resp = client.post(URL, json=cos)

    assert resp.status_code == 400
    assert resp.json()["detail"] == "Cal indicar el nivell de la vigilància"
    assert _vigilancies(client) == []


def test_actualitzar_no_permet_treure_el_nivell(client):
    _crea(client)
    vig = _vigilancies(client)[0]

    resp = client.put(
        f"{URL}/{vig['id']}",
        json={"nivell": "  ", "updated_at": vig["updated_at"]},
    )

    assert resp.status_code == 400
    assert resp.json()["detail"] == "Cal indicar el nivell de la vigilància"
    assert _vigilancies(client)[0]["nivell"] == "2-BAT"


def test_actualitzar_una_vigilancia_antiga_sense_nivell_obliga_a_posar_lo(client, centre):
    with get_data_db_session(centre) as db:
        db.add(
            Vigilancia(
                data=date.fromisoformat(DATA),
                hora="10:00",
                tipus="Celebració",
                grups="",
                aula="Pati",
                nivell="",
                comentaris="antiga",
            )
        )
        db.commit()

    [vig] = _vigilancies(client)
    resp = client.put(
        f"{URL}/{vig['id']}",
        json={"comentaris": "canvi", "updated_at": vig["updated_at"]},
    )

    assert resp.status_code == 400
    assert resp.json()["detail"] == "Cal indicar el nivell de la vigilància"
    [sense_canvis] = _vigilancies(client)
    assert (sense_canvis["nivell"], sense_canvis["comentaris"]) == ("", "antiga")


def test_l_id_retornat_identifica_la_nova_encara_que_n_hi_hagi_d_altres_a_la_mateixa_hora(client):
    # Abans, amb el vigilant buit, l'ID compost apuntava a la primera vigilància
    # buida de la mateixa hora i nivell, no a la que s'acabava de crear.
    _crea(client, grups="2-BAT-A")
    nova = _crea(client, grups="2-BAT-B")
    resp = client.put(f"{URL}/{nova['id']}", json={"comentaris": "és la nova", "force": True})
    assert resp.status_code == 200
    comentaris = {v["grups"]: v["comentaris"] for v in _vigilancies(client)}
    assert comentaris == {"2-BAT-A": "", "2-BAT-B": "és la nova"}


def test_l_id_compost_antic_ja_no_s_accepta(client):
    # «hora|nivell|posició» podia apuntar a una altra fila: només l'id de la BD
    _crea(client, "Prof 21")
    assert client.put(f"{URL}/10:00|2-BAT|0", json={"comentaris": "amb id compost", "force": True}).status_code == 422
    assert client.delete(f"{URL}/10:00|2-BAT|0", params={"force": True}).status_code == 422
    assert _vigilancies(client)[0]["comentaris"] == ""


def test_actualitzar_demana_updated_at_i_detecta_conflictes(client):
    _crea(client, "Prof 21")
    vig = _vigilancies(client)[0]
    ruta = f"{URL}/{vig['id']}"
    assert client.put(ruta, json={"vigilant": "Prof 3"}).status_code == 400
    assert client.put(ruta, json={"vigilant": "Prof 3", "updated_at": "2000-01-01T00:00:00"}).status_code == 409
    assert client.put(ruta, json={"vigilant": "Prof 3", "updated_at": vig["updated_at"]}).status_code == 200
    assert _vigilancies(client)[0]["vigilant"] == "Prof 3"


def test_actualitzar_o_esborrar_una_vigilancia_inexistent_dona_404(client):
    assert client.put(f"{URL}/999", json={"vigilant": "Prof 3", "updated_at": "x"}).status_code == 404
    assert client.delete(f"{URL}/999", params={"updated_at": "x"}).status_code == 404


def test_esborrar_demana_updated_at(client):
    _crea(client, "Prof 21")
    vig = _vigilancies(client)[0]
    assert client.delete(f"{URL}/{vig['id']}").status_code == 400
    assert client.delete(f"{URL}/{vig['id']}", params={"updated_at": vig["updated_at"]}).status_code == 200
    assert _vigilancies(client) == []


# ------------------------------------------- substitucions derivades


def test_si_el_vigilant_te_classe_es_crea_una_substitucio_per_cobrir_la(client):
    _crea(client, "Prof 15")
    # Cap altra fila: un vigilant que no és absent no té cap VIGILANCIA_ABSENT
    assert _subs(client) == {("10:00", "Prof 15", "Anglès", "VIGILANCIA"): ""}


def test_treure_el_vigilant_esborra_la_substitucio_derivada(client):
    _crea(client, "Prof 15")
    vig = _vigilancies(client)[0]
    client.put(f"{URL}/{vig['id']}", json={"vigilant": "", "updated_at": vig["updated_at"]})
    assert _subs(client) == {}


def test_esborrar_la_vigilancia_esborra_la_substitucio_derivada(client):
    _crea(client, "Prof 15")
    vig = _vigilancies(client)[0]
    client.delete(f"{URL}/{vig['id']}", params={"updated_at": vig["updated_at"]})
    assert _subs(client) == {}


def test_el_substitut_de_la_cobertura_es_conserva_si_es_refresca_la_vigilancia(client):
    _crea(client, "Prof 15")
    cobertura = next(
        s for s in client.get(URL_SUBS, params={"include_all": True}).json() if s["tipus_absencia"] == "VIGILANCIA"
    )
    resp = client.put(f"{URL_SUBS}/10:00/Prof 15", json={"substitut": "Prof 3", "updated_at": cobertura["updated_at"]})
    assert resp.status_code == 200

    vig = _vigilancies(client)[0]
    client.put(f"{URL}/{vig['id']}", json={"comentaris": "canvi", "updated_at": vig["updated_at"]})
    assert _subs(client)[("10:00", "Prof 15", "Anglès", "VIGILANCIA")] == "Prof 3"


def test_si_el_vigilant_es_absent_es_crea_una_vigilancia_absent(client):
    _absent(client, "Prof 21")
    _crea(client, "Prof 21")
    tipus = {t for (_, prof, _, t) in _subs(client) if prof == "Prof 21"}
    assert "VIGILANCIA_ABSENT" in tipus


def test_qui_passa_a_vigilant_deixa_la_substitucio_de_la_mateixa_hora(client):
    _absent(client, "Prof 15")
    fila = client.get(URL_SUBS, params={"include_all": True}).json()[0]
    client.put(f"{URL_SUBS}/10:00/Prof 15", json={"substitut": "Prof 21", "updated_at": fila["updated_at"]})
    assert _subs(client)[("10:00", "Prof 15", "Anglès", "ABSENCIA")] == "Prof 21"

    _crea(client, "Prof 21")
    assert _subs(client)[("10:00", "Prof 15", "Anglès", "ABSENCIA")] == ""


# ---------------------------------------------------------- disponibles


def test_disponibles_classifica_cada_professor_segons_el_que_fa(client, centre):
    with get_data_db_session(centre) as db:
        GrupsAlliberatsRepository.set_for_date(db, date.fromisoformat(DATA), {"10:00": ["3-ESO-A"]})
        db.commit()
    _absent(client, "Prof 28")
    disp = _disponibles(client)
    assert disp["Prof 15"]["estat"] == "ALLIBERAT"  # el seu grup no té classe
    assert disp["Prof 21"]["estat"] == "DISPONIBLE"  # fa guàrdia
    assert disp["Prof 1"]["estat"] == "CLASSE"
    assert disp["Prof 28"]["estat"] == "ABSENT"


def test_disponibles_ordena_primer_els_alliberats_i_despres_els_de_guardia(client, centre):
    with get_data_db_session(centre) as db:
        GrupsAlliberatsRepository.set_for_date(db, date.fromisoformat(DATA), {"10:00": ["3-ESO-A"]})
        db.commit()
    ordre = [d["value"] for d in client.get(f"{URL}/10:00/disponibles").json()]
    # Els de guàrdia, entre ells per nom natural (abans, per text: 21, 28, 3)
    assert ordre[:4] == ["Prof 15", "Prof 3", "Prof 21", "Prof 28"]


def test_disponibles_en_l_ordre_del_desplegable_amb_desempat_natural(client):
    """L'ordre del desplegable de vigilants el dona el backend (la pantalla no el
    toca): per tipus (titular, alliberat, guàrdia...), categoria de Prioritats i,
    a igualtat, per nom natural (noms.ordre_alfabetic)."""
    from noms import ordre_alfabetic

    def clau(d):
        return (d["ordre_tipus"], d["categoria"])

    desempats_naturals = 0
    for hora in ["08:00", "10:00", "11:30"]:
        disp = client.get(f"{URL}/{hora}/disponibles").json()
        assert disp == sorted(disp, key=lambda d: (*clau(d), ordre_alfabetic(d["value"])))
        desempats_naturals += sum(
            clau(a) == clau(b) and a["value"] > b["value"] for a, b in zip(disp, disp[1:], strict=False)
        )
    assert desempats_naturals


def test_disponibles_marca_qui_ja_vigila_a_aquella_hora(client):
    _crea(client, "Prof 21")
    disp = _disponibles(client)
    assert disp["Prof 21"]["ja_assignat"] is True
    assert disp["Prof 3"]["ja_assignat"] is False


def test_disponibles_marca_el_titular_de_l_examen(client, centre):
    with get_data_db_session(centre) as db:
        db.add(ConfiguracioExamen(assignatura="Anglès", grup="2-BAT-A", titular="Prof 3", aula=""))
        db.commit()
    disp = _disponibles(client, tipus="Anglès", grups="2-BAT-A")
    assert disp["Prof 3"]["es_titular"] is True
    assert disp["Prof 21"]["es_titular"] is False


def test_disponibles_en_bloc_dona_el_mateix_que_d_un_en_un(client):
    # Els textos es netegen igual (buit → sense valor); les repetides es
    # responen un cop i les que no tenen hora, cap.
    examen = {"tipus": " Anglès ", "grups": " 2-BAT-A ", "aula": " A1 "}
    queries = [
        {"hora": "10:00"},
        {"hora": " 11:30 ", "tipus": " ", "grups": ""},
        {"hora": "10:00", **examen},
        {"hora": "10:00"},
        {"hora": "  "},
    ]
    resp = client.post(f"{URL}/disponibles-batch", json={"queries": queries})
    assert resp.status_code == 200
    resultats = resp.json()["results"]
    # La clau, la consulta neta en JSON (sense tipus, només l'hora): la torna a fer el frontend
    assert list(resultats) == [
        '["10:00",null,null,null,null]',
        '["11:30",null,null,null,null]',
        '["10:00","Anglès","2-BAT-A","A1",null]',
    ]
    assert resultats['["10:00",null,null,null,null]'] == client.get(f"{URL}/10:00/disponibles").json()
    assert (
        resultats['["11:30",null,null,null,null]']
        == client.get(f"{URL}/ 11:30 /disponibles", params={"tipus": " ", "grups": ""}).json()
    )
    assert (
        resultats['["10:00","Anglès","2-BAT-A","A1",null]']
        == client.get(f"{URL}/10:00/disponibles", params=examen).json()
    )


def test_dues_consultes_en_bloc_amb_una_barra_als_textos_no_es_confonen(client):
    # Codex (vigilàncies, 13): amb la clau «hora|tipus|grups|aula», «Prova|Oral» + «G1»
    # i «Prova» + «Oral|G1» donaven la mateixa clau i se'n perdia una
    queries = [
        {"hora": "10:00", "tipus": "Prova|Oral", "grups": "G1"},
        {"hora": "10:00", "tipus": "Prova", "grups": "Oral|G1"},
    ]
    resp = client.post(f"{URL}/disponibles-batch", json={"queries": queries})
    assert resp.status_code == 200 and len(resp.json()["results"]) == 2


# ------------------------------------------------ ajuda del vigilant


def _ajuda(client, nom, hora="10:00"):
    resp = client.get(f"{URL}/{hora}/professor", params={"nom": nom})
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_l_ajuda_diu_la_classe_i_les_vigilancies_de_l_hora_i_del_dia(client):
    _crea(client, "Prof 1", grups="2-BAT-A")
    _crea(client, "Prof 1", grups="2-BAT-B")
    _crea(client, "Prof 1", hora="08:00")
    ajuda = _ajuda(client, "Prof 1")
    assert ajuda["estat"] == "classe"
    assert (ajuda["activitat"]["assignatura"], ajuda["activitat"]["grup"]) == ("E.F.", "3-ESO-C")
    assert [v["grups"] for v in ajuda["vigilancies_hora"]] == ["2-BAT-A", "2-BAT-B"]
    assert ajuda["vigilancies_dia"] == 3


def test_l_ajuda_fa_servir_la_mateixa_regla_que_els_disponibles(client, centre):
    with get_data_db_session(centre) as db:
        GrupsAlliberatsRepository.set_for_date(db, date.fromisoformat(DATA), {"10:00": ["3-ESO-A"]})
        db.commit()
    _absent(client, "Prof 28")
    disponibles = _disponibles(client)
    for nom, estat in (
        ("Prof 15", "alliberat"),
        ("Prof 21", "disponible"),
        ("Prof 1", "classe"),
        ("Prof 28", "absent"),
    ):
        assert disponibles[nom]["estat"].lower() == estat
        assert _ajuda(client, nom)["estat"] == estat
    assert _ajuda(client, "Prof 28")["tipus_absencia"]


def test_el_tipus_d_absencia_es_el_de_l_hora_consultada(client, centre):
    # Un servei a una hora i una absència a una altra, el mateix dia: cada hora
    # diu el seu tipus (abans, el de la primera fila llegida per a totes dues).
    with get_data_db_session(centre) as db:
        for hora, tipus in (("08:00", "SERVEI"), ("10:00", "ABSENCIA")):
            SubstitucioRepository.create(
                db,
                {
                    "data": date.fromisoformat(DATA),
                    "hora": hora,
                    "professor_absent": "Prof 28",
                    "tipus_absencia": tipus,
                },
            )
        db.commit()
    for hora, tipus in (("08:00", "SERVEI"), ("10:00", "ABSENCIA")):
        assert _ajuda(client, "Prof 28", hora=hora)["tipus_absencia"] == tipus


def test_l_ajuda_diu_les_substitucions_que_fa_a_aquella_hora(client):
    _absent(client, "Prof 15")
    fila = client.get(URL_SUBS, params={"include_all": True}).json()[0]
    client.put(f"{URL_SUBS}/10:00/Prof 15", json={"substitut": "Prof 21", "updated_at": fila["updated_at"]})
    substitucions = _ajuda(client, "Prof 21")["substitucions"]
    assert [(s["professor_absent"], s["assignatura"]) for s in substitucions] == [("Prof 15", "Anglès")]
    assert _ajuda(client, "Prof 21", hora="08:00")["substitucions"] == []


def test_l_ajuda_d_un_nom_que_no_es_a_l_horari(client):
    ajuda = _ajuda(client, "Ningú")
    assert (ajuda["estat"], ajuda["activitat"], ajuda["vigilancies_dia"]) == ("fora_de_l_horari", None, 0)


def test_l_ajuda_neteja_els_espais_del_nom(client):
    assert _ajuda(client, "  Prof 1 ")["professor"] == "Prof 1"


def test_la_regla_de_l_estat_a_l_hora_amb_tots_els_estats():
    context = services.ContextDisponibles(
        activitats_per_hora={
            "10:00": {
                "Lliure": ("", ""),
                "Guàrdia": ("Guàrdia", ""),
                "Reunió": ("Reunió", ""),
                "Classe": ("Mates", "1A"),
                "Alliberat": ("Mates", "1B"),
                "Absent": ("Mates", "1C"),
            }
        },
        absents_coberts={"Coberta"},
        absents_per_professor={"Absent": {"10:00"}},
        absents_tipus={("Absent", "10:00"): "MALALTIA"},
        grups_sense_classe_per_hora={"10:00": {"1B"}},
        prioritats={"Guàrdia"},
    )
    estats = {
        p: services.estat_a_l_hora(context, "10:00", p).estat
        for p in ("Coberta", "Absent", "Alliberat", "Guàrdia", "Reunió", "Classe", "Lliure")
    }
    assert estats == {
        "Coberta": "DE BAIXA",
        "Absent": "ABSENT",
        "Alliberat": "ALLIBERAT",
        "Guàrdia": "DISPONIBLE",
        "Reunió": "LLIURE",
        "Classe": "CLASSE",
        "Lliure": "LLIURE",
    }
    assert services.estat_a_l_hora(context, "10:00", "Absent").tipus_absencia == "MALALTIA"


# ------------------------------------------------ assignació automàtica


def _comprova_assignacions_valides(client):
    vigs = _vigilancies(client)
    per_hora = {}
    for v in vigs:
        if v["vigilant"]:
            per_hora.setdefault(v["hora"], []).append(v["vigilant"])
    for hora, vigilants in per_hora.items():
        assert len(vigilants) == len(set(vigilants)), f"vigilant repetit a les {hora}"


@pytest.mark.parametrize(
    "vigilancia",
    [
        # Sense disponibles, només fa servir alliberats (i no n'hi ha)
        {},
        # Prof 48 té classe amb 1-BAT-A: sense marca manual no pot vigilar (fer examen no l'allibera)
        {"grups": "1-BAT-A", "tipus": "Música", "nivell": "1-BAT"},
    ],
    ids=["sense disponibles", "fer examen no allibera"],
)
def test_assignar_pendents_sense_ningu_que_pugui_vigilar_no_assigna_res(client, vigilancia):
    _crea(client, **vigilancia)
    resp = client.post(f"{URL}/assign/pendents")
    assert resp.status_code == 200
    assert resp.json()["assigned_count"] == 0
    assert _vigilants(client) == {vigilancia.get("grups", "2-BAT-A"): ""}


def test_assignar_pendents_amb_alliberats(client, centre):
    with get_data_db_session(centre) as db:
        GrupsAlliberatsRepository.set_for_date(db, date.fromisoformat(DATA), {"10:00": ["3-ESO-A"]})
        db.commit()
    _crea(client)
    assert client.post(f"{URL}/assign/pendents").json()["assigned_count"] == 1
    assert _vigilants(client) == {"2-BAT-A": "Prof 15"}


def test_assignar_pendents_amb_disponibles_fa_servir_professors_de_guardia(client):
    _crea(client, grups="2-BAT-A")
    _crea(client, grups="2-BAT-B")
    resp = client.post(f"{URL}/assign/pendents", params={"disponibles": True})
    assert resp.json() == {"assigned_count": 2, "remaining_count": 0, "sense_vigilancies": False}
    assert set(_vigilants(client).values()) <= {"Prof 3", "Prof 21", "Prof 28"}
    _comprova_assignacions_valides(client)


def test_assignar_pendents_respecta_el_pes_dins_de_la_categoria():
    # A les 10:00 fan guàrdia Prof 3, 21 i 28 (pes 1) i Prof 32 fa C.D. (pes 5),
    # tots a la mateixa categoria: ha de guanyar sempre qui té més pes.
    centre = nova_institucio(amb_xml=True, prioritats=[("Disponibles", [("Guàrdia", 1), ("C.D.", 5)])])
    client = _admin_de(centre)
    for grup in ("2-BAT-A", "2-BAT-B", "1-BAT-A"):
        client.post(f"{URL}/clear")
        _crea(client, grups=grup)
        client.post(f"{URL}/assign/pendents", params={"disponibles": True})
        assert _vigilants(client)[grup] == "Prof 32"
        vig = next(v for v in _vigilancies(client) if v["grups"] == grup)
        client.delete(f"{URL}/{vig['id']}", params={"force": True})


def test_assignar_pendents_no_fa_servir_absents(client):
    _absent(client, "Prof 3")
    _absent(client, "Prof 28")
    _crea(client)
    client.post(f"{URL}/assign/pendents", params={"disponibles": True})
    assert _vigilants(client) == {"2-BAT-A": "Prof 21"}


def test_assignar_titulars_posa_el_titular_si_esta_disponible(client, centre):
    with get_data_db_session(centre) as db:
        db.add(ConfiguracioExamen(assignatura="Anglès", grup="2-BAT-A", titular="Prof 3", aula=""))
        db.commit()
    _crea(client)
    resp = client.post(f"{URL}/assign/titulars")
    assert resp.status_code == 200
    assert resp.json()["assigned_count"] == 1
    assert _vigilants(client) == {"2-BAT-A": "Prof 3"}


@pytest.mark.parametrize("ruta", ["assign/titulars", "assign/pendents"])
def test_assignar_sense_vigilancies(client, ruta):
    resp = client.post(f"{URL}/{ruta}")
    assert resp.status_code == 200
    assert resp.json()["assigned_count"] == 0


# ------------------------------------------------- netejar


def test_netejar_buida_els_vigilants_i_les_substitucions_derivades(client):
    _crea(client, "Prof 15", grups="2-BAT-A")
    _crea(client, "Prof 21", grups="2-BAT-B")
    resp = client.post(f"{URL}/clear")
    assert resp.json()["cleared_count"] == 2
    assert _vigilants(client) == {"2-BAT-A": "", "2-BAT-B": ""}
    assert _subs(client) == {}


def test_ordenar(client):
    assert client.post(f"{URL}/sort").status_code == 404
    _crea(client)
    assert client.post(f"{URL}/sort").json()["sorted_count"] == 1


def test_vigilant_que_despres_queda_absent_no_perd_cap_cobertura(client):
    # Prof 15 vigila a les 10:00, hora en què tenia Anglès amb 3-ESO-A, i
    # després se'l marca absent: cal cobrir la seva classe i també l'examen.
    _crea(client, "Prof 15")
    _absent(client, "Prof 15")
    files = _subs(client)
    assert files[("10:00", "Prof 15", "Anglès", "ABSENCIA")] == ""  # la classe
    assert any(t == "VIGILANCIA_ABSENT" and p == "Prof 15" for (_, p, _, t) in files)  # l'examen
    # La classe la cobreix l'ABSENCIA: no hi ha també una VIGILANCIA (seria doble).
    assert ("10:00", "Prof 15", "Anglès", "VIGILANCIA") not in files

    examen = next(
        s
        for s in client.get(URL_SUBS, params={"include_all": True}).json()
        if s["tipus_absencia"] == "VIGILANCIA_ABSENT"
    )
    resp = client.put(f"{URL_SUBS}/10:00/Prof 15", json={"substitut": "Prof 3", "updated_at": examen["updated_at"]})
    assert resp.status_code == 200

    # Tornar a desar la vigilància (refresca les substitucions) no perd res.
    vig = _vigilancies(client)[0]
    client.put(f"{URL}/{vig['id']}", json={"comentaris": "canvi", "updated_at": vig["updated_at"]})
    despres = _subs(client)
    assert despres[("10:00", "Prof 15", "Anglès", "ABSENCIA")] == ""
    tipus_a = {k: v for k, v in despres.items() if k[3] == "VIGILANCIA_ABSENT"}
    assert list(tipus_a.values()) == ["Prof 3"]


def test_la_llista_de_vigilancies_identifica_el_dia_pel_cami(client):
    fila = _crea(client, "-- selecciona vigilant --")  # el placeholder es desa buit
    resposta = client.get("/api/vigilancies/2026-4-20")
    assert resposta.status_code == 200, resposta.text
    assert resposta.json() == [
        {
            "id": fila["id"],
            "db_id": 1,
            "hora": "10:00",
            "tipus": "Anglès",
            "grups": "2-BAT-A",
            "aula": "A1",
            "vigilant": "",
            "comentaris": "",
            "nivell": "2-BAT",
            "ordre": 0,
            "updated_at": fila["updated_at"],
        }
    ]
    seguent = client.get("/api/vigilancies/2026-04-21")
    assert seguent.status_code == 200, seguent.text
    assert seguent.json() == []


def test_les_hores_i_els_noms_amb_espais_es_desen_nets(client):
    """Les lectures no fan strip(): la neteja és a l'entrada (noms.NomNet)."""
    fila = _crea(client, vigilant=" Prof 21 ", hora=" 10:00 ")
    assert (fila["hora"], fila["vigilant"]) == ("10:00", "Prof 21")
    resp = client.put(f"{URL}/{fila['id']}", json={"hora": " 11:30 ", "updated_at": fila["updated_at"]})
    assert resp.status_code == 200, resp.text
    assert [(v["hora"], v["vigilant"]) for v in _vigilancies(client)] == [("11:30", "Prof 21")]
    _absent(client, "Prof 15", hores=(" 10:00 ",))
    assert {(h, p) for h, p, _, t in _subs(client) if t == "ABSENCIA"} == {("10:00", "Prof 15")}
    # Les consultes per hora també: el vigilant és el de la fila de les 11:30
    assert _disponibles(client, hora=" 11:30 ", vigilancia_id="")["Prof 21"]["ja_assignat"]
