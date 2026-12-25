"""
Tests de les rutes de substitucions (substitucions/router.py) a través de l'API.

Cada test treballa sobre una institució temporal amb l'horari d'exemple
(data/exemple/teachers.xml) i les prioritats mínimes de suport_api: hi ha
substituts disponibles si fan guàrdia sense grup o si tenen el grup alliberat.

Escenari base, dilluns 20/04/2026, Prof 15 absent:
  10:00  Anglès 3-ESO-A   (a la mateixa hora fan guàrdia Prof 3, Prof 21 i Prof 28)
  11:30  Anglès 1-ESO-A
  12:30  Pares            (activitat sense grup)
"""

import contextlib
import io
import random
from datetime import date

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

from database import get_data_db_session
from grups.disponibilitat import GestorAlliberats
from grups.repositories import GrupsAlliberatsRepository
from horari.domain import Dia
from horari.lector import GestorHorariWeb
from models import Substitucio
from prioritats import router as prioritats
from prioritats.repositories import NoSubstituirRepository
from rate_limit import limiter
from substitucions import domain, services
from substitucions import router as substitucions
from substitucions.repositories import SubstitucioRepository
from vigilancies.repositories import VigilanciaRepository

APP = crea_app(substitucions.router, prioritats.router)
DATA = "2026-04-20"  # dilluns
URL = f"/api/substitucions/{DATA}"
ABSENT = "Prof 15"
HORES_ABSENT = ["10:00", "11:30", "12:30"]

with contextlib.redirect_stdout(io.StringIO()):
    HORARI = GestorHorariWeb(str(XML_EXEMPLE))


@pytest.fixture(autouse=True)
def _limiter_net():
    limiter.reset()
    yield


def _admin_de(institucio, client=None):
    nom = f"admin_{unic()}"
    crea_usuari(nom, institucio, "admin")
    return entra(client or client_per(APP), nom)


@pytest.fixture
def centre():
    return nova_institucio(amb_xml=True)


@pytest.fixture
def client(centre):
    return _admin_de(centre)


def _marca_absencia(client, professor=ABSENT, hores=HORES_ABSENT, **extra):
    body = {"hores_absencia": hores, "updated_at_map": {}, **extra}
    return client.put(f"{URL}/absencies/{professor}", json=body)


def _subs(client, include_all=False):
    resp = client.get(URL, params={"include_all": include_all})
    assert resp.status_code == 200, resp.text
    return resp.json()


def _sub(client, hora, professor=ABSENT):
    return next(s for s in _subs(client, include_all=True) if s["hora"] == hora and s["professor_absent"] == professor)


def _assigna(client, hora, substitut, professor=ABSENT, **extra):
    body = {"substitut": substitut, "updated_at": _sub(client, hora, professor)["updated_at"], **extra}
    return client.put(f"{URL}/{hora}/{professor}", json=body)


# ------------------------------------------------------------------ accés


def test_cada_institucio_nomes_veu_les_seves_substitucions(client, centre):
    _marca_absencia(client)
    altre = _admin_de(nova_institucio(amb_xml=True))
    assert _subs(altre, include_all=True) == []
    # Tampoc no pot modificar-les: per a ella no existeixen.
    resp = altre.put(f"{URL}/10:00/{ABSENT}", json={"substitut": "Prof 21", "force": True})
    assert resp.status_code == 404


@pytest.mark.parametrize(
    "metode, ruta",
    [
        ("get", "/api/substitucions/20-04-2026"),
        ("post", "/api/substitucions/20-04-2026/generar"),
        ("get", "/api/substitucions/2026-13-01/10:00/disponibles"),
    ],
)
def test_data_amb_format_invalid_dona_400(client, metode, ruta):
    assert getattr(client, metode)(ruta).status_code == 400


def test_institucio_sense_xml_ho_indica(client):
    sense_xml = _admin_de(nova_institucio(amb_xml=False))
    resp = sense_xml.get(URL)
    assert resp.status_code == 400
    assert resp.json()["detail"]["xml_missing"] is True


# -------------------------------------------------------------- absències


def test_marcar_absencia_crea_una_fila_per_hora_amb_l_activitat_de_l_horari(client):
    resp = _marca_absencia(client)
    assert resp.status_code == 200
    assert resp.json()["hores_afegides"] == 3

    substitucions = _subs(client, include_all=True)
    assert all(s["id"] for s in substitucions)
    files = [(s["hora"], s["assignatura"], s["grup"], s["substitut"], s["tipus_absencia"]) for s in substitucions]
    assert files == [
        ("10:00", "Anglès", "3-ESO-A", "", "ABSENCIA"),
        ("11:30", "Anglès", "1-ESO-A", "", "ABSENCIA"),
        ("12:30", "Pares", "", "", "ABSENCIA"),
    ]


def test_marcar_absencia_sense_updated_at_map_es_rebutja(client):
    resp = client.put(f"{URL}/absencies/{ABSENT}", json={"hores_absencia": ["10:00"]})
    assert resp.status_code == 400


def test_treure_una_hora_d_absencia_n_esborra_la_fila(client):
    _marca_absencia(client)
    resp = _marca_absencia(client, hores=["10:00", "12:30"])
    assert resp.json()["hores_eliminades"] == 1
    assert [s["hora"] for s in _subs(client, include_all=True)] == ["10:00", "12:30"]


@pytest.mark.parametrize("regenerar_tot", [None, False, True])
def test_absencia_i_servei_conviuen_per_al_mateix_professor(client, regenerar_tot):
    # «Genera pendents» i «Regenera tot» conserven el tipus de cada hora
    resp = _marca_absencia(client, hores=["10:00"], hores_servei=["11:30"])
    assert resp.status_code == 200
    if regenerar_tot is not None:
        assert client.post(f"{URL}/generar", params={"regenerar_tot": regenerar_tot}).status_code == 200
    tipus = {s["hora"]: s["tipus_absencia"] for s in _subs(client, include_all=True)}
    assert tipus == {"10:00": "ABSENCIA", "11:30": "SERVEI"}


@pytest.mark.parametrize("regenerar_tot", [False, True])
def test_generar_treu_les_absencies_de_qui_ja_no_es_a_l_horari(client, centre, regenerar_tot):
    # L'horari on sortia s'havia pujat per error i ja s'ha esborrat: les files quedaven
    # sense assignatura (no es veien enlloc) i ja no es podien treure
    with get_data_db_session(centre) as db:
        db.add(Substitucio(data=date.fromisoformat(DATA), hora="10:00", professor_absent="Prof d'un altre horari"))
        db.commit()
    _marca_absencia(client)
    cos = client.post(f"{URL}/generar", params={"regenerar_tot": regenerar_tot}).json()
    assert cos["avisos"] == [{"codi": "absents_fora_de_l_horari", "params": {"professors": "Prof d'un altre horari"}}]
    assert {s["professor_absent"] for s in _subs(client, include_all=True)} == {ABSENT}


def test_absencia_modificada_per_un_altre_usuari_dona_conflicte(client):
    _marca_absencia(client)
    resp = _marca_absencia(client, hores=["10:00"], updated_at_map={"10:00": "2000-01-01T00:00:00"})
    assert resp.status_code == 409


# --------------------------------------------------------- vista per defecte


@pytest.mark.parametrize(
    "activitat, amb_grup, visibles",
    [
        ("Pares", False, ["10:00", "11:30"]),
        # FUNCIONAMENT.md, apartat 5: abans, la pantalla només ho mirava a les
        # files sense grup (i el frontend ho tornava a filtrar pel seu compte)
        ("Anglès", True, ["12:30"]),
    ],
)
def test_la_vista_per_defecte_amaga_les_activitats_de_no_substituir(client, centre, activitat, amb_grup, visibles):
    amagades = [HORARI.get_activitat("Dilluns", hora, ABSENT) for hora in HORES_ABSENT if hora not in visibles]
    assert {(a["assignatura"], bool(a["grup"])) for a in amagades} == {(activitat, amb_grup)}
    with get_data_db_session(centre) as db:
        NoSubstituirRepository.create(db, activitat)
        db.commit()
    _marca_absencia(client)
    assert [s["hora"] for s in _subs(client)] == visibles
    assert [s["hora"] for s in _subs(client, include_all=True)] == HORES_ABSENT


def test_la_vista_per_defecte_sempre_mostra_les_vigilancies_d_un_vigilant_absent(client, centre):
    # No és una hora de l'horari del professor (l'assignatura «VIGILÀNCIA» n'és
    # només l'etiqueta), i «No substituir» decideix quines hores de l'horari
    # cal cobrir
    from datetime import date

    from models import Substitucio

    with get_data_db_session(centre) as db:
        NoSubstituirRepository.create(db, "VIGILÀNCIA")
        db.add(
            Substitucio(
                data=date.fromisoformat(DATA),
                hora="11:30",
                professor_absent="Prof 3",
                assignatura="VIGILÀNCIA",
                grup="1-ESO-A",
                tipus_absencia="VIGILANCIA_ABSENT",
            )
        )
        db.commit()
    assert [(s["hora"], s["tipus_absencia"]) for s in _subs(client)] == [("11:30", "VIGILANCIA_ABSENT")]


def test_la_vista_per_defecte_amaga_grups_alliberats(client, centre):
    with get_data_db_session(centre) as db:
        GrupsAlliberatsRepository.set_for_date(db, date.fromisoformat(DATA), {"10:00": ["3-ESO-A"]})
        db.commit()
    _marca_absencia(client)
    assert "10:00" not in [s["hora"] for s in _subs(client)]


# ------------------------------------------------------------------ generar


def _te_classe_amb_grup(professor, hora):
    act = HORARI.get_activitat("Dilluns", hora, professor) or {}
    return bool(act.get("grup"))


def test_generar_assigna_substituts_que_estan_lliures(client):
    _marca_absencia(client)
    resp = client.post(f"{URL}/generar")
    assert resp.status_code == 200
    cos = resp.json()
    assert cos["avisos"] == []
    assert cos["assignades"] + cos["pendents"] == cos["total"]
    assert cos["assignades"] > 0

    per_hora = {}
    for s in _subs(client, include_all=True):
        if not s["substitut"]:
            continue
        assert s["substitut"] != s["professor_absent"]
        assert s["substitut"] != ABSENT
        assert not _te_classe_amb_grup(s["substitut"], s["hora"]), s
        per_hora.setdefault(s["hora"], []).append(s["substitut"])
    for hora, substituts in per_hora.items():
        assert len(substituts) == len(set(substituts)), f"substitut repetit a les {hora}"


def test_generar_desempata_amb_l_atzar_injectat(client, monkeypatch):
    class AtzarControlat:
        def __init__(self):
            self.crides = []

        def choices(self, candidats, *, weights, k):
            self.crides.append(list(candidats))
            return [candidats[-1]]

    rng = AtzarControlat()
    monkeypatch.setattr(services, "_atzar", lambda: rng)
    _marca_absencia(client, hores=["10:00"])

    resp = client.post(f"{URL}/generar")

    assert resp.status_code == 200
    assert len(rng.crides[0]) == 3
    assert _sub(client, "10:00")["substitut"] == rng.crides[0][-1][0]


@pytest.mark.parametrize("operacio", ["pendents", "regenera", "reassigna", "millora"])
def test_assignacio_aplica_els_pesos_de_la_bd(monkeypatch, operacio):
    centre = nova_institucio(
        amb_xml=True, prioritats=[("Candidats", [("Guàrdia", 3), ("Pares", 1)]), ("Inferior", ["ED"])]
    )
    client = _admin_de(centre)
    with get_data_db_session(centre) as db:
        for activitat in ["Guàrdia", "Pares", "ED"]:
            NoSubstituirRepository.create(db, activitat)
        db.commit()

    class AtzarRegistrat(random.Random):
        def __init__(self):
            super().__init__(20261108)
            self.crides = []

        def choices(self, candidats, *, weights, k):
            resultat = super().choices(candidats, weights=weights, k=k)
            self.crides.append((list(candidats), list(weights), resultat[0]))
            return resultat

    rng = AtzarRegistrat()
    monkeypatch.setattr(services, "_atzar", lambda: rng)
    assert _marca_absencia(client, hores=["10:00"]).status_code == 200
    if operacio in {"reassigna", "millora"}:
        if operacio == "millora":
            # Disponible en una categoria inferior: el canvia la millora final.
            assert _assigna(client, "10:00", "Prof 13").status_code == 200
        resp = client.post(f"{URL}/reassign-problematics")
    else:
        resp = client.post(f"{URL}/generar", params={"regenerar_tot": operacio == "regenera"})

    assert resp.status_code == 200, resp.text
    candidats, pesos, escollit = rng.crides[0]
    # Prof 37 (pes 1) té menys part que els de guàrdia (pes 3) i no entra a l'empat
    assert {c[0]: pes for c, pes in zip(candidats, pesos, strict=True)} == {
        "Prof 3": 3,
        "Prof 21": 3,
        "Prof 28": 3,
    }
    assert _sub(client, "10:00")["substitut"] == escollit[0]
    with get_data_db_session(centre) as db:
        fila = next(
            s for s in SubstitucioRepository.get_by_date(db, date.fromisoformat(DATA)) if s.professor_absent == ABSENT
        )
        assert fila.substitut == escollit[0]
        assert fila.tipus_substitut == f"disponible ({escollit[1]})"


def test_qui_deixa_una_guardia_per_substituir_genera_una_substitucio_encadenada(client):
    _marca_absencia(client, hores=["10:00"])
    client.post(f"{URL}/generar")
    files = _subs(client, include_all=False)
    principal = next(s for s in files if s["professor_absent"] == ABSENT)
    assert principal["substitut"]
    encadenada = next(s for s in files if s["professor_absent"] == principal["substitut"])
    assert (encadenada["hora"], encadenada["assignatura"]) == ("10:00", "Guàrdia")
    assert encadenada["tipus_absencia"] == "ENCADENADA"
    # En mode edició (include_all) les encadenades no es mostren.
    assert all(s["tipus_absencia"] != "ENCADENADA" for s in _subs(client, include_all=True))


def test_generar_dues_vegades_no_duplica_files(client):
    _marca_absencia(client)
    client.post(f"{URL}/generar")
    primer = sorted((s["hora"], s["professor_absent"]) for s in _subs(client))
    client.post(f"{URL}/generar")
    assert sorted((s["hora"], s["professor_absent"]) for s in _subs(client)) == primer


def test_generar_dues_vegades_conserva_l_estat_de_totes_les_files(client, monkeypatch):
    _marca_absencia(client, hores=["10:00"])

    primera = client.post(f"{URL}/generar")
    assert primera.status_code == 200, primera.text

    def projeccio():
        return [
            (
                fila["hora"],
                fila["professor_absent"],
                fila["assignatura"],
                fila["grup"],
                fila["substitut"],
                fila["tipus_absencia"],
            )
            for fila in _subs(client)
        ]

    estat_inicial = projeccio()

    class AtzarQueCanviariaElsSubstituts:
        def choices(self, candidats, *, weights, k):
            ocupats = {fila[4] for fila in estat_inicial if fila[4]}
            return [next((candidat for candidat in candidats if candidat[0] not in ocupats), candidats[-1])]

    monkeypatch.setattr(services, "_atzar", AtzarQueCanviariaElsSubstituts)
    segona = client.post(f"{URL}/generar")

    assert segona.status_code == 200, segona.text
    assert projeccio() == estat_inicial
    assert segona.json()["total"] == len(estat_inicial)


def test_generar_respecta_el_substitut_assignat_a_ma(client):
    _marca_absencia(client, hores=["10:00"])
    assert _assigna(client, "10:00", "Prof 21").status_code == 200
    client.post(f"{URL}/generar")
    assert _sub(client, "10:00")["substitut"] == "Prof 21"


# ---------------------------------------------------- assignació manual


def test_assignar_a_ma_calcula_el_tipus_de_substitut(client):
    _marca_absencia(client, hores=["10:00"])
    resp = _assigna(client, "10:00", "Prof 21")
    assert resp.status_code == 200
    assert "avisos" not in resp.json()
    assert resp.json()["updated_at"]
    assert _sub(client, "10:00")["substitut"] == "Prof 21"


def test_assignar_sense_updated_at_es_rebutja(client):
    _marca_absencia(client, hores=["10:00"])
    resp = client.put(f"{URL}/10:00/{ABSENT}", json={"substitut": "Prof 21"})
    assert resp.status_code == 400


def test_assignar_amb_updated_at_antic_dona_conflicte(client):
    _marca_absencia(client, hores=["10:00"])
    resp = client.put(f"{URL}/10:00/{ABSENT}", json={"substitut": "Prof 21", "updated_at": "2000-01-01T00:00:00"})
    assert resp.status_code == 409


def test_assignar_amb_id_actualitza_la_fila_exacta_encara_que_updated_at_no_coincideixi(
    client,
    centre,
):
    _marca_absencia(client, hores=["10:00"])
    with get_data_db_session(centre) as db:
        SubstitucioRepository.create(
            db,
            {
                "data": date.fromisoformat(DATA),
                "hora": "10:00",
                "professor_absent": ABSENT,
                "assignatura": "Vigilància",
                "grup": "3-ESO-A",
                "tipus_absencia": "VIGILANCIA_ABSENT",
            },
        )
        db.commit()
        files = SubstitucioRepository.get_by_date(db, date.fromisoformat(DATA))
        absencia = next(f for f in files if f.tipus_absencia == "ABSENCIA")
        vigilancia = next(f for f in files if f.tipus_absencia == "VIGILANCIA_ABSENT")

    resp = client.put(
        f"{URL}/10:00/{ABSENT}",
        json={
            "id": vigilancia.id,
            "substitut": "Prof 21",
            "updated_at": "2000-01-01T00:00:00",
            "force": True,
        },
    )
    assert resp.status_code == 200, resp.text

    with get_data_db_session(centre) as db:
        files = {f.id: f for f in SubstitucioRepository.get_by_date(db, date.fromisoformat(DATA))}
    assert files[absencia.id].substitut == ""
    assert files[vigilancia.id].substitut == "Prof 21"


def test_assignar_amb_id_inexistent_no_modifica_la_fila_de_la_url(client):
    assert _marca_absencia(client, hores=["10:00"]).status_code == 200
    abans = _subs(client, include_all=True)

    resp = _assigna(client, "10:00", "Prof 21", id="999999")

    assert resp.status_code == 404, resp.text
    assert resp.json()["codi"] == "substitucio_id_no_trobat"
    assert resp.json()["params"] == {"id": "999999", "data": DATA}
    assert _subs(client, include_all=True) == abans


@pytest.mark.parametrize(
    "hora, professor", [("11:30", ABSENT), ("10:00", "Prof 30")], ids=["altra_hora", "altre_professor"]
)
def test_assignar_amb_id_que_no_concorda_amb_la_url(client, hora, professor):
    assert _marca_absencia(client, hores=["10:00", "11:30"]).status_code == 200
    assert _marca_absencia(client, professor="Prof 30", hores=["10:00"]).status_code == 200
    fila = _sub(client, "10:00")
    abans = _subs(client, include_all=True)

    resp = client.put(
        f"{URL}/{hora}/{professor}",
        json={"id": fila["id"], "substitut": "Prof 21", "updated_at": fila["updated_at"]},
    )

    assert resp.status_code == 400, resp.text
    assert resp.json()["codi"] == "substitucio_id_no_concorda"
    assert _subs(client, include_all=True) == abans


@pytest.mark.parametrize("versio_coincident", [True, False], ids=["versio_coincident", "primera_fila_amb_force"])
def test_editar_sense_id_tria_la_fila_per_versio(client, centre, versio_coincident):
    assert _marca_absencia(client, hores=["10:00"]).status_code == 200
    absencia = _sub(client, "10:00")
    with get_data_db_session(centre) as db:
        servei = SubstitucioRepository.create(
            db,
            {
                "data": date.fromisoformat(DATA),
                "hora": "10:00",
                "professor_absent": ABSENT,
                "assignatura": "Servei",
                "tipus_absencia": "SERVEI",
            },
        )
        id_servei, versio_servei = str(servei.id), servei.updated_at.isoformat()
        db.commit()
    assert versio_servei != absencia["updated_at"]

    resp = client.put(
        f"{URL}/10:00/{ABSENT}",
        json={
            "comentaris": "Comentari per a una sola fila",
            "updated_at": versio_servei if versio_coincident else "2000-01-01T00:00:00",
            "force": not versio_coincident,
        },
    )

    assert resp.status_code == 200, resp.text
    id_editada, id_intacta = (id_servei, absencia["id"]) if versio_coincident else (absencia["id"], id_servei)
    with get_data_db_session(centre) as db:
        files = {fila.id: fila for fila in SubstitucioRepository.get_by_date(db, date.fromisoformat(DATA))}
    assert set(files) == {id_editada, id_intacta}
    assert files[id_editada].comentaris == "Comentari per a una sola fila"
    assert files[id_intacta].comentaris == ""
    assert files[id_editada].updated_at == resp.json()["updated_at"]
    assert files[id_intacta].updated_at == (absencia["updated_at"] if versio_coincident else versio_servei)


@pytest.mark.parametrize(
    "substitut, tipus_esperat",
    [
        ("Prof 21", "disponible (Guàrdia)"),
        ("Prof 2", ""),
    ],
    ids=["disponible", "fora_de_la_llista"],
)
def test_assignacio_manual_desa_el_tipus_segon_els_disponibles(client, centre, substitut, tipus_esperat):
    assert _marca_absencia(client, hores=["10:00"]).status_code == 200
    fila_id = _sub(client, "10:00")["id"]
    with get_data_db_session(centre) as db:
        SubstitucioRepository.update(
            db, int(fila_id), {"substitut": "Prof 28", "tipus_substitut": "Tipus desat anteriorment"}
        )
        db.commit()

    resp = _assigna(client, "10:00", substitut)

    assert resp.status_code == 200, resp.text
    with get_data_db_session(centre) as db:
        fila = next(f for f in SubstitucioRepository.get_by_date(db, date.fromisoformat(DATA)) if f.id == fila_id)
    assert fila.substitut == substitut
    assert fila.tipus_substitut == tipus_esperat


def test_moure_substitut_no_desa_cap_canvi_si_falla_el_calcul_del_tipus(client, centre, monkeypatch):
    assert _marca_absencia(client, hores=["10:00"]).status_code == 200
    assert _marca_absencia(client, professor="Prof 30", hores=["10:00"]).status_code == 200
    assert _assigna(client, "10:00", "Prof 21", professor="Prof 30").status_code == 200
    with get_data_db_session(centre) as db:
        abans = SubstitucioRepository.get_by_date(db, date.fromisoformat(DATA))
    desti = next(fila for fila in abans if fila.professor_absent == ABSENT)

    def disponibles_que_falla(*_args):
        raise RuntimeError("error simulat calculant els disponibles")

    monkeypatch.setattr(GestorAlliberats, "get_tots_disponibles", disponibles_que_falla)

    with pytest.raises(RuntimeError, match="error simulat calculant els disponibles"):
        client.put(
            f"{URL}/10:00/{ABSENT}", json={"substitut": "Prof 21", "updated_at": desti.updated_at, "moure": True}
        )

    with get_data_db_session(centre) as db:
        assert SubstitucioRepository.get_by_date(db, date.fromisoformat(DATA)) == abans


def test_editar_nomes_comentaris_conserva_el_substitut_i_el_tipus_desat(client, centre):
    assert _marca_absencia(client, hores=["10:00"]).status_code == 200
    fila_id = _sub(client, "10:00")["id"]
    tipus_desat = "Guàrdia (text històric)"
    with get_data_db_session(centre) as db:
        SubstitucioRepository.update(db, int(fila_id), {"substitut": "Prof 21", "tipus_substitut": tipus_desat})
        db.commit()
        abans = SubstitucioRepository.get_by_date(db, date.fromisoformat(DATA))[0]

    resp = client.put(
        f"{URL}/10:00/{ABSENT}", json={"comentaris": "Material a la sala de professors", "updated_at": abans.updated_at}
    )

    assert resp.status_code == 200, resp.text
    with get_data_db_session(centre) as db:
        despres = next(f for f in SubstitucioRepository.get_by_date(db, date.fromisoformat(DATA)) if f.id == fila_id)
    assert despres.comentaris == "Material a la sala de professors"
    assert despres.substitut == abans.substitut == "Prof 21"
    assert despres.tipus_substitut == abans.tipus_substitut == tipus_desat


def test_substitucio_inexistent_dona_404(client):
    resp = client.put(f"{URL}/10:00/Prof 99", json={"substitut": "Prof 21", "force": True})
    assert resp.status_code == 404


def test_no_es_pot_assignar_qui_te_classe_a_aquella_hora(client):
    _marca_absencia(client, hores=["10:00"])
    assert _te_classe_amb_grup("Prof 1", "10:00")
    resp = _assigna(client, "10:00", "Prof 1")
    assert resp.status_code == 400
    assert "CLASSE" in resp.json()["detail"]


def test_si_el_grup_del_substitut_esta_alliberat_se_li_pot_assignar(client, centre):
    grup = HORARI.get_activitat("Dilluns", "10:00", "Prof 1")["grup"]
    with get_data_db_session(centre) as db:
        GrupsAlliberatsRepository.set_for_date(db, date.fromisoformat(DATA), {"10:00": [grup]})
        db.commit()
    _marca_absencia(client, hores=["10:00"])
    assert _assigna(client, "10:00", "Prof 1").status_code == 200


def test_no_es_pot_assignar_un_professor_absent(client):
    _marca_absencia(client, hores=["10:00"])
    _marca_absencia(client, professor="Prof 21", hores=["10:00"])
    resp = _assigna(client, "10:00", "Prof 21")
    assert resp.status_code == 400
    assert "ABSENT" in resp.json()["detail"]


def test_no_es_pot_assignar_el_mateix_substitut_dues_vegades_a_la_mateixa_hora(client):
    _marca_absencia(client, hores=["10:00"])
    _marca_absencia(client, professor="Prof 1", hores=["10:00"])
    assert _assigna(client, "10:00", "Prof 21").status_code == 200
    resp = _assigna(client, "10:00", "Prof 21", professor="Prof 1")
    assert resp.status_code == 400
    assert "SUBSTITUT" in resp.json()["detail"]


def test_no_es_pot_assignar_qui_vigila_un_examen_a_aquella_hora(client, centre):
    with get_data_db_session(centre) as db:
        VigilanciaRepository.create(
            db,
            date.fromisoformat(DATA),
            {
                "hora": "10:00",
                "tipus": "examen",
                "grups": "2-BAT-A",
                "aula": "",
                "vigilant": "Prof 21",
                "nivell": "2-BAT",
            },
        )
        db.commit()
    _marca_absencia(client, hores=["10:00"])
    resp = _assigna(client, "10:00", "Prof 21")
    assert resp.status_code == 400
    assert "VIGILANT" in resp.json()["detail"]


def test_si_el_substitut_vigila_i_es_absent_la_pantalla_rep_l_error_de_vigilancia(client, centre):
    assert _marca_absencia(client, hores=["10:00"]).status_code == 200
    assert _marca_absencia(client, professor="Prof 21", hores=["10:00"]).status_code == 200
    with get_data_db_session(centre) as db:
        VigilanciaRepository.create(
            db,
            date.fromisoformat(DATA),
            {
                "hora": "10:00",
                "tipus": "examen",
                "grups": "2-BAT-A",
                "aula": "",
                "vigilant": "Prof 21",
                "nivell": "2-BAT",
            },
        )
        db.commit()
    abans = _subs(client, include_all=True)

    resp = _assigna(client, "10:00", "Prof 21")

    # La pantalla veu el primer error: vigilància té precedència sobre absència.
    assert resp.status_code == 400, resp.text
    assert resp.json()["codi"] == "substitut_vigilant"
    assert resp.json()["detail"] == "Prof 21 ja està assignat com a VIGILANT a les 10:00"
    assert _subs(client, include_all=True) == abans


def test_no_es_pot_assignar_substitut_a_una_activitat_que_no_se_substitueix(client, centre):
    with get_data_db_session(centre) as db:
        NoSubstituirRepository.create(db, "Pares")
        db.commit()
    _marca_absencia(client, hores=["12:30"])
    assert _assigna(client, "12:30", "Prof 21").status_code == 400


def test_buidar_el_substitut_el_deixa_pendent(client):
    _marca_absencia(client, hores=["10:00"])
    _assigna(client, "10:00", "Prof 21")
    assert _assigna(client, "10:00", "").status_code == 200
    assert _sub(client, "10:00")["estat"] == "pendent"


# ------------------------------------------------ consultes auxiliars


def test_hores_professor_separa_classes_d_activitats_que_no_se_substitueixen(client, centre):
    with get_data_db_session(centre) as db:
        NoSubstituirRepository.create(db, "Pares")
        db.commit()
    resp = client.get(f"{URL}/hores-professor/{ABSENT}")
    assert resp.status_code == 200
    assert resp.json() == {
        "hores_amb_classe": ["10:00", "11:30", "15:00", "16:00"],
        "hores_al_centre": ["12:30"],
    }


def test_els_noms_amb_barra_o_coixinet_arriben_sencers_a_les_rutes(client):
    """El nom va codificat a l'últim tros de la URL (frontend: encodeURIComponent);
    amb «/» Starlette el descodifica abans d'encaminar, per això aquests trossos
    són `{professor:path}` (i `{assignatura:path}` a «No substituir»): la ruta el
    rep sencer en lloc d'un 404."""
    from urllib.parse import quote

    for nom in ["Prof / 1", "Prof #1", "Prof ?1"]:
        url = quote(nom, safe="")
        assert client.get(f"{URL}/hores-professor/{url}").status_code == 200, nom
        resp = client.put(f"{URL}/absencies/{url}", json={"hores_absencia": [], "hores_servei": []})
        assert resp.json().get("codi") == "falta_updated_at_map", (nom, resp.text)  # la ruta l'ha rebut
        resp = client.put(f"{URL}/{quote('10:00', safe='')}/{url}", json={"substitut": "", "force": True})
        assert resp.json().get("detail") != "Not Found", (nom, resp.text)
        assert client.post("/api/prioritats/no-substituir", json={"assignatura": nom}).status_code == 200
        resp = client.delete(f"/api/prioritats/no-substituir/{url}")
        assert resp.status_code == 200, (nom, resp.text)
        assert nom not in client.get("/api/prioritats/no-substituir").json()["assignatures"], nom


def test_disponibles_marca_qui_ja_esta_assignat_o_absent(client, centre):
    # Absents, només els de DiaEscolar.absents_per_hora (absència o servei): el
    # substitut amb la seva encadenada no ho és, ni el vigilant amb una cobertura
    # VIGILANCIA (desada aquí a mà: amb grup, l'horari no el dona com a disponible).
    _marca_absencia(client, hores=["10:00"])
    _marca_absencia(client, professor="Prof 3", hores=[], hores_servei=["10:00"])
    _assigna(client, "10:00", "Prof 21")
    with get_data_db_session(centre) as db:
        vigilancia = {
            "hora": "10:00",
            "tipus": "examen",
            "grups": "2-BAT-A",
            "aula": "",
            "vigilant": "Prof 28",
            "nivell": "2-BAT",
        }
        VigilanciaRepository.create(db, date.fromisoformat(DATA), vigilancia)
        cobertura = {"hora": "10:00", "professor_absent": "Prof 28", "assignatura": "Guàrdia"}
        SubstitucioRepository.create(
            db, {"data": date.fromisoformat(DATA), **cobertura, "tipus_absencia": "VIGILANCIA"}
        )
        db.commit()
    resp = client.get(f"{URL}/10:00/disponibles")
    assert resp.status_code == 200
    per_prof = {d["professor"]: d for d in resp.json()["disponibles"]}

    assert {"Prof 3", "Prof 21", "Prof 28"} <= set(per_prof)
    estat = {p: (per_prof[p]["absent"], per_prof[p]["ja_assignat"], per_prof[p]["ocupat_vigilancia"]) for p in per_prof}
    assert estat["Prof 3"] == (True, False, False)
    assert estat["Prof 21"] == (False, True, False)
    assert estat["Prof 28"] == (False, False, True)
    bloc = client.post(f"{URL}/disponibles-batch", json={"hores": ["10:00"]})
    assert bloc.json()["results"]["10:00"] == resp.json()
    # Ningú amb classe amb grup no surt com a disponible.
    assert not any(_te_classe_amb_grup(p, "10:00") for p in per_prof)


@pytest.mark.parametrize(
    "data, hores",
    [
        ("2026-04-20", ["08:00", "10:00", "11:30"]),
        ("2026-04-21", ["09:00", "12:30", "16:00"]),
    ],
)
def test_disponibles_en_bloc_son_identics_als_de_cada_hora(client, data, hores):
    resposta = client.post(f"/api/substitucions/{data}/disponibles-batch", json={"hores": hores})
    assert resposta.status_code == 200, resposta.text

    resultats = resposta.json()["results"]
    assert list(resultats) == hores
    for hora in hores:
        individual = client.get(f"/api/substitucions/{data}/{hora}/disponibles")
        assert individual.status_code == 200, individual.text
        assert resultats[hora] == individual.json()


def test_disponibles_en_l_ordre_del_desplegable_amb_desempat_natural(client):
    """L'ordre del desplegable de substituts el dona el backend (la pantalla no el
    toca): de baixa i ocupats al final, per categoria i, a igualtat, per nom natural
    (noms.ordre_alfabetic: «Prof 9» abans de «Prof 10»)."""
    from noms import ordre_alfabetic

    def clau(d):
        ocupat = d["absent"] or d["de_baixa"] or d["ocupat_vigilancia"] or d["ja_assignat"]
        return (d["de_baixa"], ocupat, d["categoria"])

    desempats_naturals = 0
    for hora in ["08:00", "10:00", "11:30"]:
        disp = client.get(f"{URL}/{hora}/disponibles").json()["disponibles"]
        assert disp == sorted(disp, key=lambda d: (*clau(d), ordre_alfabetic(d["professor"])))
        desempats_naturals += sum(
            clau(a) == clau(b) and a["professor"] > b["professor"] for a, b in zip(disp, disp[1:], strict=False)
        )
    assert desempats_naturals  # hi ha empats en què el text pla donaria un altre ordre


# ------------------------------------------------- reassignar problemàtics


def test_reassignar_treu_substituts_que_ara_tenen_classe(client, centre):
    _marca_absencia(client, hores=["10:00"])
    # Prof 1 té classe a les 10:00: l'API no el deixaria assignar, així que es
    # desa directament, com si l'horari hagués canviat després d'assignar-lo.
    with get_data_db_session(centre) as db:
        fila = next(f for f in SubstitucioRepository.get_by_date(db, date.fromisoformat(DATA)) if f.hora == "10:00")
        SubstitucioRepository.update(db, int(fila.id), {"substitut": "Prof 1"})
        db.commit()
    resp = client.post(f"{URL}/reassign-problematics")
    assert resp.status_code == 200
    assert resp.json()["avisos"] == []
    assert resp.json()["cleared"] == 1
    assert _sub(client, "10:00")["substitut"] != "Prof 1"


# ----------------------------------------------- errors interns


def test_assignar_no_desa_cap_canvi_si_falla_la_validacio_de_l_horari(client, centre, monkeypatch):
    assert _marca_absencia(client, hores=["10:00"]).status_code == 200
    with get_data_db_session(centre) as db:
        abans = SubstitucioRepository.get_by_date(db, date.fromisoformat(DATA))

    def horari_que_falla(_dia):
        raise RuntimeError("error simulat de validació")

    monkeypatch.setattr(Dia, "horari", property(horari_que_falla))

    with pytest.raises(RuntimeError, match="error simulat de validació"):
        client.put(f"{URL}/10:00/{ABSENT}", json={"substitut": "Prof 21", "updated_at": abans[0].updated_at})

    with get_data_db_session(centre) as db:
        assert SubstitucioRepository.get_by_date(db, date.fromisoformat(DATA)) == abans


def _te_exc_info(caplog, text):
    return any(text in record.getMessage() and record.exc_info for record in caplog.records)


def test_generar_avisa_si_falla_la_cobertura_d_un_vigilant(client, centre, monkeypatch, caplog):
    with get_data_db_session(centre) as db:
        VigilanciaRepository.create(
            db,
            date.fromisoformat(DATA),
            {
                "hora": "10:00",
                "tipus": "examen",
                "grups": "Grup de prova",
                "aula": "",
                "vigilant": "Prof 21",
                "nivell": "Nivell de prova",
            },
        )
        db.commit()

    def activitat_que_falla(_horari, _dia, _hora, _professor):
        raise RuntimeError("error simulat de cobertura")

    monkeypatch.setattr(GestorHorariWeb, "get_activitat", activitat_que_falla)

    resp = client.post(f"{URL}/generar")

    assert resp.status_code == 200, resp.text
    assert resp.json()["avisos"] == [{"codi": "cobertures_vigilants_fallides", "params": {}}]
    assert _te_exc_info(caplog, "No s'han pogut generar les substitucions dels vigilants")


# Regla: el que allibera un professor és que el seu grup estigui marcat sense
# classe. Que el grup tingui un examen (una vigilància) no n'hi ha prou: pot
# tenir classe igualment.


def _vigilancia_del_grup_de_prof_1(centre):
    grup = HORARI.get_activitat("Dilluns", "10:00", "Prof 1")["grup"]
    with get_data_db_session(centre) as db:
        VigilanciaRepository.create(
            db,
            date.fromisoformat(DATA),
            {
                "hora": "10:00",
                "tipus": "examen",
                "grups": grup,
                "aula": "",
                "vigilant": "",
                "nivell": grup.rsplit("-", 1)[0],
            },
        )
        db.commit()
    return grup


def test_reassignar_mante_qui_te_el_grup_sense_classe(client, centre):
    grup = HORARI.get_activitat("Dilluns", "10:00", "Prof 1")["grup"]
    with get_data_db_session(centre) as db:
        GrupsAlliberatsRepository.set_for_date(db, date.fromisoformat(DATA), {"10:00": [grup]})
        db.commit()
    _marca_absencia(client, hores=["10:00"])
    assert _assigna(client, "10:00", "Prof 1").status_code == 200
    assert client.post(f"{URL}/reassign-problematics").json()["cleared"] == 0
    assert _sub(client, "10:00")["substitut"] == "Prof 1"


def test_reassignar_no_allibera_per_tenir_el_grup_d_examen(client, centre):
    _vigilancia_del_grup_de_prof_1(centre)
    _marca_absencia(client, hores=["10:00"])
    with get_data_db_session(centre) as db:
        fila = next(f for f in SubstitucioRepository.get_by_date(db, date.fromisoformat(DATA)) if f.hora == "10:00")
        SubstitucioRepository.update(db, int(fila.id), {"substitut": "Prof 1"})
        db.commit()
    assert client.post(f"{URL}/reassign-problematics").json()["cleared"] == 1
    assert _sub(client, "10:00")["substitut"] != "Prof 1"


def test_assignar_a_ma_no_allibera_per_tenir_el_grup_d_examen(client, centre):
    # Pot ser un examen extra: el grup continua tenint classe amb Prof 1.
    _vigilancia_del_grup_de_prof_1(centre)
    _marca_absencia(client, hores=["10:00"])
    resp = _assigna(client, "10:00", "Prof 1")
    assert resp.status_code == 400
    assert "CLASSE" in resp.json()["detail"]


# ------------------------------------------------- moure un substitut


def test_moure_un_substitut_d_una_altra_substitucio_de_la_mateixa_hora(client):
    _marca_absencia(client, hores=["10:00"])
    _marca_absencia(client, professor="Prof 30", hores=["10:00"])
    assert _assigna(client, "10:00", "Prof 3").status_code == 200

    # Sense «moure», com sempre: ja és substitut a aquella hora
    resp = _assigna(client, "10:00", "Prof 3", professor="Prof 30")
    assert resp.status_code == 400 and "SUBSTITUT" in resp.json()["detail"]

    resp = _assigna(client, "10:00", "Prof 3", professor="Prof 30", moure=True)
    assert resp.status_code == 200, resp.text
    assert resp.json()["alliberades"] == [
        {"hora": "10:00", "professor_absent": ABSENT, "assignatura": "Anglès", "grup": "3-ESO-A"}
    ]
    assert _sub(client, "10:00", "Prof 30")["substitut"] == "Prof 3"
    assert _sub(client, "10:00")["substitut"] == ""


def test_moure_no_se_salta_les_altres_comprovacions(client):
    _marca_absencia(client, hores=["10:00"])
    _marca_absencia(client, professor="Prof 30", hores=["10:00"])
    assert _assigna(client, "10:00", "Prof 3").status_code == 200

    # Prof 1 té classe a les 10:00: ni movent-lo
    resp = _assigna(client, "10:00", "Prof 1", professor="Prof 30", moure=True)
    assert resp.status_code == 400 and "CLASSE" in resp.json()["detail"]
    assert _sub(client, "10:00")["substitut"] == "Prof 3"


# ------------------------------------------------------------------ ordre


def _ordre(client):
    return [(s["hora"], s["professor_absent"], s["tipus_absencia"]) for s in _subs(client)]


def test_regenerar_tot_no_canvia_l_ordre_de_les_files(client):
    # Les encadenades depenen de quin substitut tria el motor (pot variar);
    # la resta de files han de quedar sempre al mateix lloc.
    def no_encadenades():
        return [f for f in _ordre(client) if f[2] != "ENCADENADA"]

    _marca_absencia(client)
    _marca_absencia(client, professor="Prof 1", hores=["10:00", "11:30"])
    client.post(f"{URL}/generar", params={"regenerar_tot": True})
    primer = no_encadenades()
    for _ in range(3):
        client.post(f"{URL}/generar", params={"regenerar_tot": True})
        assert no_encadenades() == primer


def test_dins_de_cada_hora_per_curs_i_l_encadenada_sota_la_seva_substitucio(client):
    # 10:00: Prof 15 fa Anglès amb 3-ESO-A i Prof 1, E.F. amb 3-ESO-C
    _marca_absencia(client, hores=["10:00"])
    _marca_absencia(client, professor="Prof 1", hores=["10:00"])
    client.post(f"{URL}/generar")
    files = [s for s in _subs(client) if s["hora"] == "10:00"]
    assert [s["professor_absent"] for s in files if s["tipus_absencia"] == "ABSENCIA"] == ["Prof 15", "Prof 1"]
    # Cada encadenada, just a sota de la fila del seu professor com a substitut
    for i, fila in enumerate(files):
        if fila["tipus_absencia"] == "ENCADENADA":
            assert files[i - 1]["substitut"] == fila["professor_absent"]


def test_la_llista_es_pot_ordenar_per_professor_absent_dins_de_cada_hora(client):
    _marca_absencia(client, hores=["10:00"])
    _marca_absencia(client, professor="Prof 1", hores=["10:00"])
    client.post(f"{URL}/generar")

    def absents(ordre):
        resp = client.get(URL, params={"ordre": ordre})
        assert resp.status_code == 200, resp.text
        return [s["professor_absent"] for s in resp.json() if s["tipus_absencia"] == "ABSENCIA"]

    assert absents("curs") == ["Prof 15", "Prof 1"]  # 3-ESO-A, 3-ESO-C
    assert absents("professor") == ["Prof 1", "Prof 15"]
    assert client.get(URL, params={"ordre": "nom"}).status_code == 400


@pytest.mark.parametrize(
    "motiu,codi,missatge",
    [
        ("vigilancia", "substitut_vigilant", "Prof 21 ja està assignat com a VIGILANT a les 10:00"),
        ("absent", "substitut_absent", "Prof 21 està ABSENT a les 10:00!"),
        ("baixa", "substitut_amb_absencia_coberta", "Prof 21 té una ABSÈNCIA COBERTA aquell dia!"),
        ("classe", "substitut_amb_classe", "Prof 21 té CLASSE a les 10:00 (Matèria, Grup)"),
        ("fora_horari", "substitut_fora_horari", "Prof 21 no és un professor de l’horari d’aquell dia"),
    ],
)
def test_assignacio_manual_consulta_la_regla_unica(client, monkeypatch, motiu, codi, missatge):
    _marca_absencia(client, hores=["10:00"])
    original = domain.DiaEscolar.motius_substitut
    errors = []
    error_original = services.NoValid

    def error(missatge, *, codi, params=None):
        errors.append((codi, missatge))
        return error_original(missatge, codi=codi, params=params)

    monkeypatch.setattr(services, "NoValid", error)

    def regla(self, substitut, hora, **opcions):
        if substitut == "Prof 21":
            if motiu not in opcions.get("nomes", {motiu}):
                return []
            return [{"motiu": motiu, "classe_assignatura": "Matèria", "classe_grup": "Grup"}]
        return original(self, substitut, hora, **opcions)

    monkeypatch.setattr(domain.DiaEscolar, "motius_substitut", regla)
    resp = _assigna(client, "10:00", "Prof 21")
    assert resp.status_code == 400
    assert errors == [(codi, missatge)]
    assert resp.json()["detail"] == missatge
    assert resp.json()["codi"] == codi and resp.json()["params"]["substitut"] == "Prof 21"
    assert _sub(client, "10:00")["substitut"] == ""


# Una sola regla per a la tria manual i l'automàtica (i Vigilàncies): una hora
# amb grup però sense assignatura no és classe. Comptat el 12/12 amb el lector de
# l'app a tots els XML locals i a la còpia anonimitzada: 0 activitats així.
@pytest.mark.parametrize("grup", ["Grup", "   "])
def test_una_hora_amb_grup_i_sense_assignatura_no_impedeix_substituir(client, monkeypatch, grup):
    _marca_absencia(client, hores=["10:00"])
    original = GestorHorariWeb.get_activitat

    def activitat(self, dia, hora, professor):
        if professor == "Prof 21" and hora == "10:00":
            return {"assignatura": "", "grup": grup, "aula": ""}
        return original(self, dia, hora, professor)

    monkeypatch.setattr(GestorHorariWeb, "get_activitat", activitat)
    resp = _assigna(client, "10:00", "Prof 21")
    assert resp.status_code == 200, resp.text
    assert _sub(client, "10:00")["substitut"] == "Prof 21"


@pytest.mark.parametrize(
    "idioma,text",
    [
        ("ca", "Prof inventat no és un professor de l’horari d’aquell dia"),
        ("es", "Prof inventat no es un profesor del horario de ese día"),
        ("en", "Prof inventat is not a teacher in that day's timetable"),
        ("it", "Prof inventat non è un docente dell'orario di quel giorno"),
    ],
)
def test_no_es_pot_assignar_un_nom_fora_de_l_horari(client, centre, idioma, text):
    from configuracio.repositories import ConfiguracioRepository

    _marca_absencia(client, hores=["10:00"])
    with get_data_db_session(centre) as db:
        ConfiguracioRepository.set(db, "idioma", idioma)
        db.commit()
    abans = _sub(client, "10:00")
    resp = _assigna(client, "10:00", "Prof inventat", force=True)
    assert resp.status_code == 400, resp.text
    assert resp.json()["detail"] == text
    assert _sub(client, "10:00") == abans


def test_la_regla_comprova_l_xml_de_la_data_i_no_toca_les_files_existents():
    from suport_xml import amb_horari_futur, dia, professor_que_plega

    from config.context import fixa_institucio_peticio
    from models import Substitucio

    centre = amb_horari_futur()
    professor = professor_que_plega()
    fixa_institucio_peticio(centre)
    try:
        with get_data_db_session(centre) as db:
            db.add(Substitucio(data=dia(10), hora="10:00", professor_absent=ABSENT, substitut=professor))
            db.commit()
            abans = SubstitucioRepository.get_by_date(db, dia(10))
            actual = domain.DiaEscolar(db, Dia(dia(1), centre), estricte=True)
            futur = domain.DiaEscolar(db, Dia(dia(10), centre), estricte=True)
            assert actual.motius_substitut(professor, "10:00", nomes={"fora_horari"}) == []
            assert futur.motius_substitut(professor, "10:00", nomes={"fora_horari"}) == [{"motiu": "fora_horari"}]
            assert domain.substituts_no_valids(futur)[0]["motiu"] == "fora_horari"
            assert SubstitucioRepository.get_by_date(db, dia(10)) == abans
    finally:
        fixa_institucio_peticio(None)


def test_un_docent_fora_del_gestor_continua_sent_a_l_xml(client, centre):
    from configuracio.repositories import ConfiguracioRepository
    from horari.context import invalidar_horari

    with get_data_db_session(centre) as db:
        ConfiguracioRepository.set(db, "docents_fora", '["Prof 21"]')
        db.commit()
    invalidar_horari(centre)
    dia = Dia(date.fromisoformat(DATA), centre)
    with get_data_db_session(centre) as db:
        estat = domain.DiaEscolar(db, dia, estricte=True)
        assert "Prof 21" not in dia.horari.professors
        assert "Prof 21" in dia.horari.tots_professors
        assert estat.motius_substitut("Prof 21", "10:00", nomes={"fora_horari"}) == []


@pytest.mark.parametrize("operacio", ["substitut", "absencies"])
def test_cos_del_conflicte_amb_la_data_de_la_fila(client, operacio):
    assert _marca_absencia(client, hores=["10:00"]).status_code == 200
    fila = _sub(client, "10:00")
    actual = {
        "id": fila["id"],
        "data": "2026-04-20",
        "hora": "10:00",
        "professor_absent": ABSENT,
        "assignatura": "Anglès",
        "grup": "3-ESO-A",
        "aula": fila["aula"],
        "substitut": "",
        "tipus_substitut": "",
        "tipus_absencia": "ABSENCIA",
        "comentaris": "",
        "updated_at": fila["updated_at"],
    }
    antic = "2000-01-01T00:00:00"
    if operacio == "substitut":
        resposta = client.put(f"{URL}/10:00/{ABSENT}", json={"substitut": "Prof 21", "updated_at": antic})
    else:
        resposta = _marca_absencia(client, hores=["10:00"], updated_at_map={"10:00": antic})

    assert resposta.status_code == 409, resposta.text
    assert resposta.json() == {
        "detail": {
            "error": "conflict",
            "message": "Aquest registre ha estat modificat per un altre usuari",
            "current_data": actual if operacio == "substitut" else [actual],
        },
    }
