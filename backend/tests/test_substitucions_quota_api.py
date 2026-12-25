"""El saldo de la quota s'alimenta de la BD del centre (candidats desats i
fetes), també des dels camins d'API, i cada tria hi desa els candidats de l'hora."""

from datetime import date

import pytest
from suport_api import nova_institucio
from test_substitucions_api import ABSENT, DATA, URL, _assigna, _marca_absencia, _sub
from test_vigilancies_api import _admin_de, _crea

from database import get_data_db_session
from prioritats.repositories import NoSubstituirRepository
from rate_limit import limiter
from substitucions import generacio, services
from substitucions.quota import carrega_quota
from substitucions.repositories import QuotaCandidatRepository, SubstitucioRepository

# Els disponibles de dilluns a les 10:00 de l'XML d'exemple, amb les Prioritats de _prepara
CANDIDATS = {"Prof 3": "Guàrdia", "Prof 21": "Guàrdia", "Prof 28": "Guàrdia", "Prof 37": "Pares", "Prof 13": "ED"}
PESOS = {"Guàrdia": 3, "Pares": 1, "ED": 1}


@pytest.fixture(autouse=True)
def _limiter_net():
    limiter.reset()


def _historial(
    centre,
    professors=("Prof 3", "Prof 21", "Prof 28"),
    data="2026-04-13",
    hora="10:00",
    tipus="Guàrdia",
    candidats=True,
):
    """Un dia passat on els `professors` cobreixen l'hora; amb `candidats`, com si
    l'hagués triat el motor (els `professors`, amb l'activitat `tipus`). Amb els
    tres de guàrdia, el saldo de Prof 37 queda per sobre del seu."""
    with get_data_db_session(centre) as db:
        for professor in professors:
            SubstitucioRepository.create(
                db,
                {
                    "data": date.fromisoformat(data),
                    "hora": hora,
                    "professor_absent": "Prof 1",
                    "assignatura": "E.F.",
                    "substitut": professor,
                    "tipus_substitut": f"disponible ({tipus})" if professor else "",
                    "tipus_absencia": "ABSENCIA",
                },
            )
        if candidats:
            activitats = {p: tipus if p in professors else a for p, a in CANDIDATS.items()}
            QuotaCandidatRepository.desa_hora(
                db, date.fromisoformat(data), hora, [(p, a, PESOS[a]) for p, a in activitats.items()]
            )
        db.commit()


def _prepara():
    centre = nova_institucio(
        amb_xml=True, prioritats=[("Candidats", [("Guàrdia", 3), ("Pares", 1)]), ("Inferior", ["ED"])]
    )
    client = _admin_de(centre)
    with get_data_db_session(centre) as db:
        for activitat in ["Guàrdia", "Pares", "ED"]:
            NoSubstituirRepository.create(db, activitat)
        db.commit()
    return centre, client


class PrimerEmpat:
    def choices(self, candidats, *, weights, k):
        return [candidats[0]]


@pytest.mark.parametrize("operacio", ["pendents", "regenera", "reassigna", "millora", "vigilant_absent"])
def test_tots_els_camins_apliquen_quota_amb_pesos_i_historial_bd(monkeypatch, operacio):
    centre, client = _prepara()
    _historial(centre)
    carregues = []

    def carrega(db, data):
        carregues.append(data.isoformat())
        return carrega_quota(db, data)

    monkeypatch.setattr(generacio, "carrega_quota", carrega)
    monkeypatch.setattr(services, "carrega_quota", carrega)
    monkeypatch.setattr(services, "_atzar", PrimerEmpat)
    if operacio == "vigilant_absent":
        # Prof 13 fa ED sense grup: no necessita cobertura de classe.
        _crea(client, "Prof 13")
        assert _marca_absencia(client, professor="Prof 13", hores=["10:00"]).status_code == 200
    else:
        assert _marca_absencia(client, hores=["10:00"]).status_code == 200
    if operacio in {"reassigna", "millora"}:
        if operacio == "millora":
            assert _assigna(client, "10:00", "Prof 13").status_code == 200
        resp = client.post(f"{URL}/reassign-problematics")
    else:
        if operacio == "regenera":
            assert _assigna(client, "10:00", "Prof 37").status_code == 200
        resp = client.post(f"{URL}/generar", params={"regenerar_tot": operacio == "regenera"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["avisos"] == []
    assert carregues == [DATA]
    with get_data_db_session(centre) as db:
        files = SubstitucioRepository.get_by_date(db, date.fromisoformat(DATA))
        if operacio == "vigilant_absent":
            fila = next(s for s in files if s.tipus_absencia == "VIGILANCIA_ABSENT")
        else:
            fila = next(s for s in files if s.professor_absent == ABSENT)
        assert fila.substitut == "Prof 37"
        assert fila.tipus_substitut == "disponible (Pares)"
        # La tria hi ha desat els candidats de l'hora
        desats = {
            c[2]
            for c in QuotaCandidatRepository.del_curs(db, date.fromisoformat(DATA))
            if c[:2] == (date.fromisoformat(DATA), "10:00")
        }
        assert {"Prof 3", "Prof 21", "Prof 28", "Prof 37"} <= desats


@pytest.mark.parametrize(
    "data,hora,tipus,esperat",
    [
        ("2026-04-27", "10:00", "Guàrdia", "Prof 37"),  # futur ja generat
        ("2026-04-14", "10:00", "Guàrdia", "Prof 3"),  # dimarts
        ("2026-04-19", "10:00", "Guàrdia", "Prof 3"),  # diumenge
        ("2026-04-13", "11:00", "Guàrdia", "Prof 3"),  # una altra hora
        ("2026-04-13", "10:00", "ED", "Prof 3"),  # una altra categoria guardada
    ],
)
def test_franja_i_categoria_dels_candidats_desats_i_dates_futures(monkeypatch, data, hora, tipus, esperat):
    centre, client = _prepara()
    _historial(centre, data=data, hora=hora, tipus=tipus)
    monkeypatch.setattr(services, "_atzar", PrimerEmpat)
    assert _marca_absencia(client, hores=["10:00"]).status_code == 200
    assert client.post(f"{URL}/generar").status_code == 200
    assert _sub(client, "10:00")["substitut"] == esperat


HISTORIALS = {
    "les fetes amb candidats desats compten": ({}, "Prof 37"),
    "un altre centre no compta": ({"altre_centre": True}, "Prof 3"),
    "una fila pendent no és cap feta: k = 0, ningú no acumula part": ({"professors": ("", "", "")}, "Prof 3"),
    "sense candidats desats (triats a mà), les fetes no toquen el saldo": ({"candidats": False}, "Prof 3"),
}


@pytest.mark.parametrize(("historial", "esperat"), HISTORIALS.values(), ids=HISTORIALS)
def test_nomes_compten_les_fetes_dels_candidats_desats_del_centre(monkeypatch, historial, esperat):
    centre, client = _prepara()
    altre, _ = _prepara()
    historial = dict(historial)
    _historial(altre if historial.pop("altre_centre", False) else centre, **historial)
    monkeypatch.setattr(services, "_atzar", PrimerEmpat)
    assert _marca_absencia(client, hores=["10:00"]).status_code == 200
    assert client.post(f"{URL}/generar").status_code == 200
    assert _sub(client, "10:00")["substitut"] == esperat


def test_una_modificacio_manual_de_l_historial_canvia_la_tria(monkeypatch):
    centre, client = _prepara()
    passat = "/api/substitucions/2026-04-13"
    monkeypatch.setattr(services, "_atzar", PrimerEmpat)
    assert (
        client.put(f"{passat}/absencies/{ABSENT}", json={"hores_absencia": ["10:00"], "updated_at_map": {}}).status_code
        == 200
    )
    assert client.post(f"{passat}/generar").status_code == 200  # el motor tria Prof 3 i desa els candidats
    assert [f["substitut"] for f in client.get(passat).json() if f["hora"] == "10:00"] == ["Prof 3"]
    assert _marca_absencia(client, hores=["10:00"]).status_code == 200
    assert client.post(f"{URL}/generar").status_code == 200
    assert _sub(client, "10:00")["substitut"] == "Prof 21"
    assert client.put(f"{passat}/10:00/{ABSENT}", json={"substitut": "Prof 21", "force": True}).status_code == 200
    assert client.post(f"{URL}/generar", params={"regenerar_tot": True}).status_code == 200
    assert _sub(client, "10:00")["substitut"] == "Prof 3"
    with get_data_db_session(centre) as db:
        files = SubstitucioRepository.get_by_date(db, date.fromisoformat("2026-04-13"))
        assert files[0].substitut == "Prof 21"
        assert files[0].tipus_substitut == "disponible (Guàrdia)"


def test_simultanies_es_trien_alhora(monkeypatch):
    from substitucions import assignacio

    centre, client = _prepara()
    _historial(centre)
    ks = []
    escull = assignacio.escull_candidats_amb_quota

    def espia(candidats, quota, hora, k, rng):
        ks.append(k)
        return escull(candidats, quota, hora, k, rng)

    monkeypatch.setattr(assignacio, "escull_candidats_amb_quota", espia)

    class UltimEmpat:
        def choices(self, candidats, *, weights, k):
            return [candidats[-1]]

    monkeypatch.setattr(services, "_atzar", UltimEmpat)
    assert _marca_absencia(client, hores=["10:00"]).status_code == 200
    assert _marca_absencia(client, professor="Prof 48", hores=["10:00"]).status_code == 200
    assert client.post(f"{URL}/generar").status_code == 200
    with get_data_db_session(centre) as db:
        files = SubstitucioRepository.get_by_date(db, date.fromisoformat(DATA))
        # Una sola tria de dues: Prof 37 pel temps sense cobrir la franja (saldo empatat
        # amb els de guàrdia); els altres tres, empatats: l'atzar tria l'últim
        assert {s.substitut for s in files if s.substitut} == {"Prof 37", "Prof 28"}
    assert ks == [2]


def test_generar_i_regenerar_no_es_compten_a_si_mateixos(monkeypatch):
    _, client = _prepara()
    monkeypatch.setattr(services, "_atzar", PrimerEmpat)
    assert _marca_absencia(client, hores=["10:00"]).status_code == 200
    for _ in range(3):
        assert client.post(f"{URL}/generar", params={"regenerar_tot": True}).status_code == 200
        assert _sub(client, "10:00")["substitut"] == "Prof 3"


def test_motor_i_vigilant_absent_comparteixen_el_saldo(monkeypatch):
    centre, client = _prepara()
    _historial(centre)

    class UltimEmpat:
        def choices(self, candidats, *, weights, k):
            return [candidats[-1]]

    monkeypatch.setattr(services, "_atzar", UltimEmpat)
    _crea(client, "Prof 13")
    assert _marca_absencia(client, professor="Prof 13", hores=["10:00"]).status_code == 200
    assert _marca_absencia(client, hores=["10:00"]).status_code == 200
    assert client.post(f"{URL}/generar").status_code == 200
    with get_data_db_session(centre) as db:
        files = SubstitucioRepository.get_by_date(db, date.fromisoformat(DATA))
        principal = next(s for s in files if s.professor_absent == ABSENT)
        vigilant = next(s for s in files if s.tipus_absencia == "VIGILANCIA_ABSENT")
        assert principal.substitut == "Prof 37"
        assert vigilant.substitut == "Prof 28"


def test_la_quota_de_diumenge_compta_nomes_els_diumenges(monkeypatch):
    import xml.etree.ElementTree as ET
    from copy import deepcopy

    from database import get_data_dir_for_institucio

    centre, client = _prepara()
    cami = get_data_dir_for_institucio(centre) / "teachers.xml"
    arbre = ET.parse(cami)
    # Horari de prova de set dies, amb les mateixes classes i guàrdies dilluns i diumenge.
    for professor in arbre.getroot().findall("Teacher"):
        dilluns = professor.find("Day[@name='Dilluns']")
        if dilluns is not None:
            ET.SubElement(professor, "Day", name="Dissabte")
            diumenge = deepcopy(dilluns)
            diumenge.set("name", "Diumenge")
            professor.append(diumenge)
    arbre.write(cami, encoding="utf-8")
    monkeypatch.setattr(services, "_atzar", PrimerEmpat)

    ruta = "/api/substitucions/2026-04-19"
    absencia = client.put(f"{ruta}/absencies/{ABSENT}", json={"hores_absencia": ["10:00"], "updated_at_map": {}})
    assert absencia.status_code == 200, absencia.text

    for data, esperat in (("2026-04-13", "Prof 3"), ("2026-04-12", "Prof 37")):
        _historial(centre, data=data)
        generat = client.post(f"{ruta}/generar", params={"regenerar_tot": True})
        assert generat.status_code == 200, generat.text
        resposta = client.get(ruta)
        assert resposta.status_code == 200, resposta.text
        [fila] = resposta.json()
        assert fila["substitut"] == esperat


def _hores(centre):
    """(hores amb alguna fila coberta, candidats desats per hora) del dia DATA."""
    dia = date.fromisoformat(DATA)
    with get_data_db_session(centre) as db:
        cobertes = {h for d, h, _ in SubstitucioRepository.fetes_del_curs(db, dia) if d == dia}
        candidats: dict[str, set] = {}
        for d, hora, professor, _, _ in QuotaCandidatRepository.del_curs(db, dia):
            if d == dia:
                candidats.setdefault(hora, set()).add(professor)
    return cobertes, candidats


def _invariant(centre):
    """Tota hora amb alguna fila coberta té candidats desats, i cap altra; els retorna."""
    cobertes, candidats = _hores(centre)
    assert set(candidats) == cobertes
    return candidats


def test_qualsevol_camin_que_escriu_o_canvia_el_dia_refa_els_candidats(monkeypatch):
    centre, client = _prepara()
    monkeypatch.setattr(services, "_atzar", PrimerEmpat)
    assert _marca_absencia(client, hores=["10:00"]).status_code == 200
    assert _invariant(centre) == {}  # una absència sense substitut: cap hora coberta
    # A mà, sense el motor: també compta
    assert _assigna(client, "10:00", "Prof 21").status_code == 200
    assert {"Prof 3", "Prof 21", "Prof 28", "Prof 37", "Prof 13"} <= _invariant(centre)["10:00"]
    # Canviar-lo a mà, generar (pendents i tot), reassignar
    assert _assigna(client, "10:00", "Prof 3").status_code == 200
    _invariant(centre)
    for params in ({}, {"regenerar_tot": True}):
        assert client.post(f"{URL}/generar", params=params).status_code == 200
        _invariant(centre)
    assert client.post(f"{URL}/reassign-problematics").status_code == 200
    # El que ja substitueix és candidat
    substitut = _sub(client, "10:00")["substitut"]
    assert substitut in _invariant(centre)["10:00"]
    # Una absència d'un candidat sense cap fila nova a cobrir (Prof 28 només hi té guàrdia)
    assert _marca_absencia(client, professor="Prof 28", hores=["10:00"]).status_code == 200
    assert "Prof 28" not in _invariant(centre)["10:00"]
    # Una vigilància d'examen d'un candidat (canvi de vigilàncies): deixa de ser-ho
    _crea(client, "Prof 13")
    assert "Prof 13" not in _invariant(centre)["10:00"]
    # L'absent finalment ve: l'hora ja no té cap fila coberta i es queda sense candidats
    assert _marca_absencia(client, hores=[]).status_code == 200
    assert _invariant(centre) == {}


def test_una_hora_que_es_queda_sense_cap_fila_coberta_no_deixa_part(monkeypatch):
    centre, client = _prepara()
    passat = "/api/substitucions/2026-04-13"
    monkeypatch.setattr(services, "_atzar", PrimerEmpat)
    absencia = {"hores_absencia": ["10:00"], "updated_at_map": {}}
    assert client.put(f"{passat}/absencies/{ABSENT}", json=absencia).status_code == 200
    assert client.post(f"{passat}/generar").status_code == 200  # Prof 3, amb els candidats desats
    # L'absent finalment ve: la fila s'esborra i, sense cap fila coberta, els candidats també
    assert client.put(f"{passat}/absencies/{ABSENT}", json={**absencia, "hores_absencia": []}).status_code == 200
    assert [f for f in client.get(passat).json() if f["substitut"]] == []
    with get_data_db_session(centre) as db:
        assert QuotaCandidatRepository.del_curs(db, date.fromisoformat("2026-04-13")) == []
    assert _marca_absencia(client, hores=["10:00"]).status_code == 200
    assert client.post(f"{URL}/generar").status_code == 200
    assert _sub(client, "10:00")["substitut"] == "Prof 3"  # com si no hi hagués historial
