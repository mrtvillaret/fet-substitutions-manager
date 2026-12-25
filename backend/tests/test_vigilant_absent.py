"""
Professor que té una vigilància i alhora és absent a la mateixa hora.

Regla: l'absència es registra sempre com a ABSENCIA (és el que diu que el
professor no hi és), i cobreix la seva classe. La VIGILANCIA (cobertura de la
classe d'un vigilant) només existeix si el vigilant NO és absent. Si és
absent, l'examen el cobreix la VIGILANCIA_ABSENT.

Abans, segons l'ordre en què es feien les coses, la classe quedava coberta
dues vegades (ABSENCIA + VIGILANCIA) o, en canviar el vigilant, l'absència
desapareixia del tot.

Dilluns 20/04/2026 a les 10:00: Prof 15 fa Anglès amb 3-ESO-A; Prof 3, 21 i
28 fan guàrdia.
"""

import pytest
from test_vigilancies_api import (  # noqa: F401  (fixtures)
    URL,
    URL_SUBS,
    _absent,
    _crea,
    _limiter_net,
    _vigilancies,
    centre,
    client,
)

from config import constants
from substitucions import vigilancia_absent
from substitucions.files import FilaSubstitucio
from substitucions.quota import SaldoQuota

CLASSE = ("10:00", "Prof 15", "Anglès")


def _files(client):
    return client.get(URL_SUBS, params={"include_all": True}).json()


def _totes(client):
    # include_all amaga les ENCADENADES; aquí no n'hi ha cap que interessi.
    return [
        (s["hora"], s["professor_absent"], s["assignatura"], s["tipus_absencia"], s["substitut"])
        for s in _files(client)
    ]


def _cobertures_classe(client):
    return [(t, sub) for h, p, a, t, sub in _totes(client) if (h, p, a) == CLASSE]


def _vigilancia_absent_de(client, professor):
    return [sub for h, p, a, t, sub in _totes(client) if p == professor and t == "VIGILANCIA_ABSENT"]


def _canvia_vigilant(client, nou):
    vig = _vigilancies(client)[0]
    resp = client.put(f"{URL}/{vig['id']}", json={"vigilant": nou, "updated_at": vig["updated_at"]})
    assert resp.status_code == 200


def _posa_substitut(client, tipus, substitut, professor="Prof 15"):
    fila = next(
        s
        for s in _files(client)
        if s["professor_absent"] == professor and s["hora"] == "10:00" and s["tipus_absencia"] == tipus
    )
    resp = client.put(f"{URL_SUBS}/10:00/{professor}", json={"substitut": substitut, "updated_at": fila["updated_at"]})
    assert resp.status_code == 200, resp.text


def _treu_absencia(client, professor="Prof 15"):
    resp = client.put(f"{URL_SUBS}/absencies/{professor}", json={"hores_absencia": [], "updated_at_map": {}})
    assert resp.status_code == 200


def test_vigilancia_absent_tria_a_l_atzar_dins_la_categoria(monkeypatch):
    files = [
        {
            "id": 1,
            "hora": "10:00",
            "professor_absent": "Prof absent",
            "substitut": "",
            "tipus_absencia": "VIGILANCIA_ABSENT",
        }
    ]
    actualitzacions = []

    class Alliberats:
        def get_tots_disponibles(self, dia, hora, grups):
            return [
                ("Primer candidat", "Guàrdia", "Guàrdia"),
                ("Segon candidat", "Pares", "Pares"),
            ]

    class AtzarControlat:
        def choices(self, candidats, *, weights, k):
            assert weights == [3, 3]
            assert k == 1
            return [candidats[-1]]

    monkeypatch.setattr(constants, "ORDRE_PRIORITATS", [{"Guàrdia", "Pares"}])
    # Mateix pes: empat a la quota, que decideix l'atzar
    monkeypatch.setattr(constants, "PRIORITATS", {"Guàrdia": 3, "Pares": 3})
    monkeypatch.setattr(constants, "CATEGORIES_ACTIVES", [True])
    monkeypatch.setattr(
        vigilancia_absent.SubstitucioRepository,
        "get_by_date",
        lambda db, data: [FilaSubstitucio(**f) for f in files],
    )
    monkeypatch.setattr(
        vigilancia_absent.SubstitucioRepository,
        "update",
        lambda db, sub_id, canvis: actualitzacions.append(canvis),
    )
    assignades = vigilancia_absent.assignar_substituts_pendents(
        object(),
        "2026-04-20",
        "Dilluns",
        Alliberats(),
        {"Prof absent": ["10:00"]},
        {},
        rng=AtzarControlat(),
        quota=SaldoQuota(),
    )

    assert assignades == 1
    assert actualitzacions == [
        {
            "substitut": "Segon candidat",
            "tipus_substitut": "disponible (Pares)",
        }
    ]


def _assigna_pendent(monkeypatch, disponibles, absents, ocupats=None, altres_files=(), prioritats=None, rng=None):
    """Executa el vigilant absent de les 10:00 amb uns disponibles donats."""
    files = [
        FilaSubstitucio(id=1, hora="10:00", professor_absent="Prof absent", tipus_absencia="VIGILANCIA_ABSENT"),
        *altres_files,
    ]
    actualitzacions = []

    class Alliberats:
        def get_tots_disponibles(self, dia, hora, grups):
            return list(disponibles)

    monkeypatch.setattr(constants, "ORDRE_PRIORITATS", [{"Guàrdia"}])
    monkeypatch.setattr(constants, "PRIORITATS", prioritats or {"Guàrdia": 1})
    monkeypatch.setattr(constants, "CATEGORIES_ACTIVES", [True])
    monkeypatch.setattr(vigilancia_absent.SubstitucioRepository, "get_by_date", lambda db, data: files)
    monkeypatch.setattr(
        vigilancia_absent.SubstitucioRepository,
        "update",
        lambda db, sub_id, canvis: actualitzacions.append(canvis["substitut"]),
    )
    vigilancia_absent.assignar_substituts_pendents(
        object(), "2026-04-20", "Dilluns", Alliberats(), absents, ocupats or {}, rng=rng, quota=SaldoQuota()
    )
    return actualitzacions


def test_vigilancia_absent_les_de_la_mateixa_hora_es_trien_alhora(monkeypatch):
    # Com al motor: dues pendents a les 10:00 entre pesos 3, 3 i 1 són parts 6/7,
    # 6/7 i 2/7; les fan els dos de pes 3, sense cap sorteig.
    class AtzarProhibit:
        def choices(self, *args, **kwargs):
            raise AssertionError("No calia desempatar")

    segona = FilaSubstitucio(id=2, hora="10:00", professor_absent="Prof absent 2", tipus_absencia="VIGILANCIA_ABSENT")
    assignats = _assigna_pendent(
        monkeypatch,
        [("Prof 1", "Guàrdia", "Guàrdia"), ("Prof 2", "Guàrdia", "Guàrdia"), ("Prof 3", "Pares", "Pares")],
        {"Prof absent": ["10:00"], "Prof absent 2": ["10:00"]},
        altres_files=(segona,),
        prioritats={"Guàrdia": 3, "Pares": 1},
        rng=AtzarProhibit(),
    )
    assert assignats == ["Prof 1", "Prof 2"]


def test_vigilancia_absent_un_absent_a_una_altra_hora_es_candidat(monkeypatch):
    # La mateixa regla que el motor: l'absència compta per hores, no tot el dia.
    assignats = _assigna_pendent(
        monkeypatch,
        [("Prof parcial", "Guàrdia", "Guàrdia")],
        {"Prof absent": ["10:00"], "Prof parcial": ["08:00"]},
    )
    assert assignats == ["Prof parcial"]


def test_vigilancia_absent_un_tipus_sense_categoria_no_surt_mai(monkeypatch):
    assignats = _assigna_pendent(
        monkeypatch,
        [("Prof sense categoria", "Activitat desconeguda", "Activitat desconeguda")],
        {"Prof absent": ["10:00"]},
    )
    assert assignats == []


def test_vigilancia_absent_exclou_els_absents_vigilants_i_ocupats_de_l_hora(monkeypatch):
    disponibles = [
        ("Prof absent", "Guàrdia", "Guàrdia"),
        ("Prof absent ara", "Guàrdia", "Guàrdia"),
        ("Prof vigilant", "Guàrdia", "Guàrdia"),
        ("Prof ja substitut", "Guàrdia", "Guàrdia"),
        ("Prof lliure", "Guàrdia", "Guàrdia"),
    ]
    ja_substitut = FilaSubstitucio(id=2, hora="10:00", professor_absent="Prof X", substitut="Prof ja substitut")
    assignats = _assigna_pendent(
        monkeypatch,
        disponibles,
        {"Prof absent": ["10:00"], "Prof absent ara": ["09:00", "10:00"]},
        ocupats={"10:00": {"Prof vigilant"}},
        altres_files=(ja_substitut,),
    )
    assert assignats == ["Prof lliure"]


def test_generar_cobreix_la_vigilancia_absent_amb_guardies_absents_a_una_altra_hora(client):
    # Les tres guàrdies de les 10:00 són absents a les 11:30. El motor en fa
    # servir una per a la classe de Prof 15 i el vigilant absent n'ha de trobar
    # una altra: abans s'excloïen tot el dia i la vigilància quedava pendent.
    guardies = {"Prof 3", "Prof 21", "Prof 28"}
    _crea(client, "Prof 15")
    _absent(client, "Prof 15")
    for professor in guardies:
        _absent(client, professor, hores=("11:30",))
    assert client.post(f"{URL_SUBS}/generar").status_code == 200

    [(_, substitut_classe)] = _cobertures_classe(client)
    [substitut_vigilancia] = _vigilancia_absent_de(client, "Prof 15")
    assert substitut_classe in guardies
    assert substitut_vigilancia in guardies - {substitut_classe}


# ------------------------------------------------ vigilant absent: estat


@pytest.mark.parametrize(
    "passos", [(_crea, _absent), (_absent, _crea)], ids=["vigilant i després absent", "absent i després vigilant"]
)
def test_un_vigilant_absent_en_qualsevol_ordre(client, passos):
    for pas in passos:
        pas(client, "Prof 15")
    assert _cobertures_classe(client) == [("ABSENCIA", "")]
    assert _vigilancia_absent_de(client, "Prof 15") == [""]


# ------------------------------------------- canvis posteriors (l'error)


def test_canviar_el_vigilant_no_fa_perdre_l_absencia(client):
    _crea(client, "Prof 15")
    _absent(client, "Prof 15")
    _canvia_vigilant(client, "Prof 21")
    assert _cobertures_classe(client) == [("ABSENCIA", "")]
    assert _vigilancia_absent_de(client, "Prof 15") == []


def test_treure_el_vigilant_no_fa_perdre_l_absencia(client):
    _crea(client, "Prof 15")
    _absent(client, "Prof 15")
    _canvia_vigilant(client, "")
    assert _cobertures_classe(client) == [("ABSENCIA", "")]
    assert _vigilancia_absent_de(client, "Prof 15") == []


def test_treure_l_absencia_d_un_vigilant_torna_a_cobrir_la_classe_per_la_vigilancia(client):
    _crea(client, "Prof 15")
    _absent(client, "Prof 15")
    _treu_absencia(client)
    assert _cobertures_classe(client) == [("VIGILANCIA", "")]
    assert _vigilancia_absent_de(client, "Prof 15") == []


# --------------------------------------- es conserven els substituts


def test_el_substitut_de_la_classe_es_conserva_en_marcar_l_absencia(client):
    _crea(client, "Prof 15")
    _posa_substitut(client, "VIGILANCIA", "Prof 3")
    _absent(client, "Prof 15")
    assert _cobertures_classe(client) == [("ABSENCIA", "Prof 3")]


def test_el_substitut_de_la_classe_es_conserva_en_treure_l_absencia(client):
    _crea(client, "Prof 15")
    _absent(client, "Prof 15")
    _posa_substitut(client, "ABSENCIA", "Prof 3")
    _treu_absencia(client)
    assert _cobertures_classe(client) == [("VIGILANCIA", "Prof 3")]


def test_el_substitut_de_la_classe_es_conserva_en_canviar_el_vigilant(client):
    _crea(client, "Prof 15")
    _absent(client, "Prof 15")
    _posa_substitut(client, "ABSENCIA", "Prof 3")
    _canvia_vigilant(client, "Prof 21")
    assert _cobertures_classe(client) == [("ABSENCIA", "Prof 3")]


# ----------------------------------------------------------- generar


def test_generar_no_duplica_la_classe_d_un_vigilant_absent(client):
    _crea(client, "Prof 15")
    _absent(client, "Prof 15")
    for regenerar_tot in (False, True):
        resp = client.post(f"{URL_SUBS}/generar", params={"regenerar_tot": regenerar_tot})
        assert resp.status_code == 200
        tipus = [t for t, _ in _cobertures_classe(client)]
        assert tipus == ["ABSENCIA"], (regenerar_tot, tipus)
        assert len(_vigilancia_absent_de(client, "Prof 15")) == 1


# --------------------------------------------- el que no ha de canviar


def test_un_absent_que_no_vigila_continua_amb_la_seva_absencia(client):
    _absent(client, "Prof 15")
    assert _cobertures_classe(client) == [("ABSENCIA", "")]
    assert _vigilancia_absent_de(client, "Prof 15") == []


def test_actualitzar_absencia_no_toca_la_cobertura_d_examen_d_altres_hores(client):
    # Prof 15 vigila a les 10:00 i a les 11:30 i ja és absent a les 11:30.
    # Afegir-lo absent a les 10:00 no pot esborrar la de les 11:30.
    _crea(client, "Prof 15")
    _crea(client, "Prof 15", hora="11:30")
    _absent(client, "Prof 15", hores=("11:30",))
    assert [h for h, p, a, t, sub in _totes(client) if p == "Prof 15" and t == "VIGILANCIA_ABSENT"] == ["11:30"]

    client.put(
        f"{URL_SUBS}/absencies/Prof 15",
        json={"hores_absencia": ["10:00", "11:30"], "updated_at_map": {}},
    )
    hores = sorted(h for h, p, a, t, sub in _totes(client) if p == "Prof 15" and t == "VIGILANCIA_ABSENT")
    assert hores == ["10:00", "11:30"]


def test_generar_no_duplica_la_cobertura_d_un_vigilant_sense_substitut(client):
    # Amb una altra absència el mateix dia, «generar» tornava a crear la
    # cobertura (VIGILANCIA) de la classe del vigilant si encara no tenia substitut.
    client.put(f"{URL_SUBS}/absencies/Prof 33", json={"hores_absencia": ["12:30"], "updated_at_map": {}})
    resp = client.post(
        URL,
        json={
            "hora": "12:30",
            "tipus": "Anglès",
            "grups": "1-BAT-A",
            "aula": "A04",
            "vigilant": "Prof 41",
            "nivell": "1-BAT",
        },
    )
    assert resp.status_code == 200, resp.text
    for _ in range(2):
        assert client.post(f"{URL_SUBS}/generar").status_code == 200
        cobertures = [s for h, p, a, t, s in _totes(client) if p == "Prof 41" and t == "VIGILANCIA"]
        assert len(cobertures) == 1


def test_canviar_l_hora_d_una_vigilancia_treu_la_cobertura_de_l_hora_antiga(client):
    # Prof 15 té classe a les 10:00 (Anglès 3-ESO-A): vigilar-hi crea la cobertura
    _crea(client, "Prof 15")

    def cobertures():
        return [(h, p) for h, p, a, t, s in _totes(client) if t == "VIGILANCIA"]

    assert cobertures() == [("10:00", "Prof 15")]

    vig = _vigilancies(client)[0]
    resp = client.put(f"{URL}/{vig['id']}", json={"hora": "11:30", "updated_at": vig["updated_at"]})
    assert resp.status_code == 200
    # A les 11:30 Prof 15 també té classe (Anglès 1-ESO-A): la cobertura s'hi trasllada
    assert cobertures() == [("11:30", "Prof 15")]


def test_moure_la_vigilancia_d_un_vigilant_absent_treu_la_cobertura_de_l_hora_antiga(client):
    client.put(f"{URL_SUBS}/absencies/Prof 15", json={"hores_absencia": ["08:00", "10:00"], "updated_at_map": {}})
    _crea(client, "Prof 15", hora="08:00")
    assert _vigilancia_absent_de(client, "Prof 15") == [""]

    vig = _vigilancies(client)[0]
    resp = client.put(
        f"{URL}/{vig['id']}", json={"hora": "10:00", "vigilant": "Prof 21", "updated_at": vig["updated_at"]}
    )
    assert resp.status_code == 200
    assert _vigilancia_absent_de(client, "Prof 15") == []


@pytest.mark.parametrize("canvi", [{"aula": "A2"}, {"grups": "2-BAT-B"}])
def test_editar_la_vigilancia_d_un_vigilant_absent_porta_la_cobertura_a_l_aula_i_el_grup_nous(client, canvi):
    # La cobertura conservava l'aula i el grup d'abans i l'anàlisi la deixava
    # de reconèixer: «vigilant absent sense cobertura» amb el substitut posat.
    _crea(client, "Prof 15")
    _absent(client, "Prof 15")
    _posa_substitut(client, "VIGILANCIA_ABSENT", "Prof 21")
    vig = _vigilancies(client)[0]
    resp = client.put(f"{URL}/{vig['id']}", json={**canvi, "updated_at": vig["updated_at"]})
    assert resp.status_code == 200, resp.text

    vig = _vigilancies(client)[0]
    [cobertura] = [s for s in _files(client) if s["tipus_absencia"] == "VIGILANCIA_ABSENT"]
    assert (cobertura["grup"], cobertura["aula"], cobertura["substitut"]) == (vig["grups"], vig["aula"], "Prof 21")
    tipus = [p["tipus"] for p in client.get(f"{URL}/analisi").json() if p["professor"] == "Prof 15"]
    assert tipus == ["vigilant_absent_cobert"]


def test_la_cobertura_que_ja_coincideix_amb_una_vigilancia_de_l_hora_no_es_mou(client):
    # Dues vigilàncies del mateix vigilant absent a l'hora: la cobertura que ja
    # és d'una d'elles s'hi queda, encara que l'altra tingui un id més baix.
    _crea(client, "", grups="2-BAT-A")
    _crea(client, "Prof 15", grups="2-BAT-B")
    _absent(client, "Prof 15")
    _posa_substitut(client, "VIGILANCIA_ABSENT", "Prof 21")
    vig_a = next(v for v in _vigilancies(client) if v["grups"] == "2-BAT-A")
    resp = client.put(f"{URL}/{vig_a['id']}", json={"vigilant": "Prof 15", "updated_at": vig_a["updated_at"]})
    assert resp.status_code == 200, resp.text

    [cobertura] = [s for s in _files(client) if s["tipus_absencia"] == "VIGILANCIA_ABSENT"]
    assert (cobertura["grup"], cobertura["substitut"]) == ("2-BAT-B", "Prof 21")


@pytest.mark.parametrize("vegada", range(8))
def test_genera_pendents_no_posa_dues_feines_a_la_mateixa_persona(client, centre, monkeypatch, vegada):
    # Codex V4: una absència nova rebia el substitut d'una encadenada conservada
    # (el motor la processa després de les files principals)
    from datetime import date

    from database import get_data_db_session
    from substitucions.repositories import SubstitucioRepository

    monkeypatch.setattr(constants, "ORDRE_PRIORITATS", [{"Guàrdia"}])
    monkeypatch.setattr(constants, "PRIORITATS", {"Guàrdia": 1})
    monkeypatch.setattr(constants, "CATEGORIES_ACTIVES", [True])
    _absent(client, "Prof 15")
    assert client.post(f"{URL_SUBS}/generar").status_code == 200
    _absent(client, "Prof 20")
    assert client.post(f"{URL_SUBS}/generar").status_code == 200
    with get_data_db_session(centre) as db:
        substituts = [
            s.substitut
            for s in SubstitucioRepository.get_by_date(db, date(2026, 4, 20))
            if s.hora == "10:00" and s.substitut
        ]
    assert len(substituts) == len(set(substituts)), substituts


def test_el_substitut_d_un_vigilant_absent_no_te_cobertura_de_vigilant(client, centre, monkeypatch):
    # Codex V3: a la segona generació, la guàrdia de qui cobreix la vigilància
    # del vigilant absent rebia una fila VIGILANCIA (com si vigilés), que
    # refresca_cobertures després esborrava
    from datetime import date

    from database import get_data_db_session
    from substitucions.repositories import SubstitucioRepository

    monkeypatch.setattr(constants, "ORDRE_PRIORITATS", [{"Guàrdia"}])
    monkeypatch.setattr(constants, "PRIORITATS", {"Guàrdia": 1})
    monkeypatch.setattr(constants, "CATEGORIES_ACTIVES", [True])
    _crea(client, vigilant="Prof 15", hora="10:00")
    _absent(client, "Prof 15")
    for _vegada in range(2):
        assert client.post(f"{URL_SUBS}/generar").status_code == 200
    with get_data_db_session(centre) as db:
        files = [s for s in SubstitucioRepository.get_by_date(db, date(2026, 4, 20)) if s.hora == "10:00"]
    (substitut,) = [s.substitut for s in files if s.tipus_absencia == "VIGILANCIA_ABSENT"]
    assert substitut
    assert not [s for s in files if s.tipus_absencia == "VIGILANCIA" and s.professor_absent == substitut]
    # La guàrdia que deixa té la seva encadenada, com qualsevol altre substitut
    # (una sola: a la segona generació no es repeteix)
    assert [(s.assignatura, s.tipus_absencia) for s in files if s.professor_absent == substitut] == [
        ("Guàrdia", "ENCADENADA")
    ]


def test_el_resum_de_la_generacio_compta_un_sol_cop_cada_cobertura(client, monkeypatch):
    # Codex V6: la cobertura de la classe d'un vigilant la proposava el motor i
    # es tornava a sumar des de la BD (1 pendent sortia com a 2)
    monkeypatch.setattr(constants, "ORDRE_PRIORITATS", [{"Guàrdia"}])
    monkeypatch.setattr(constants, "PRIORITATS", {"Guàrdia": 1})
    monkeypatch.setattr(constants, "CATEGORIES_ACTIVES", [False])  # cap candidat: queda pendent
    _crea(client, vigilant="Prof 15", hora="10:00")
    cos = client.post(f"{URL_SUBS}/generar").json()
    assert (cos["total"], cos["assignades"], cos["pendents"]) == (1, 0, 1)
    assert [(p["professor"], p["tipus"]) for p in cos["pendents_detall"]] == [("Prof 15", "VIGILANCIA")]


def test_una_cobertura_amagada_per_no_substituir_no_rep_substitut(client, centre, monkeypatch):
    # Codex V5: la cobertura de la classe d'un vigilant amb l'activitat a «No
    # substituir» (amagada) rebia substitut, que consumia un candidat i la quota
    from datetime import date

    from database import get_data_db_session
    from prioritats.repositories import NoSubstituirRepository
    from substitucions.repositories import SubstitucioRepository

    monkeypatch.setattr(constants, "ORDRE_PRIORITATS", [{"Guàrdia"}])
    monkeypatch.setattr(constants, "PRIORITATS", {"Guàrdia": 1})
    monkeypatch.setattr(constants, "CATEGORIES_ACTIVES", [True])
    with get_data_db_session(centre) as db:
        NoSubstituirRepository.create(db, "Anglès", date(2026, 1, 1))
        db.commit()
    _crea(client, vigilant="Prof 15", hora="10:00")
    assert client.post(f"{URL_SUBS}/generar").status_code == 200
    with get_data_db_session(centre) as db:
        files = [s for s in SubstitucioRepository.get_by_date(db, date(2026, 4, 20)) if s.hora == "10:00"]
    assert [(s.professor_absent, s.tipus_absencia, s.substitut) for s in files] == [("Prof 15", "VIGILANCIA", "")]


def _amaga(centre, grup):
    from database import get_data_db_session
    from grups.repositories import GrupsAmagatsRepository
    from horari.context import invalidar_horari

    with get_data_db_session(centre) as db:
        GrupsAmagatsRepository.set_all(db, [grup])
        db.commit()
    invalidar_horari(centre)


@pytest.mark.parametrize("cas", ["absent", "vigilant"])
def test_la_classe_d_un_grup_amagat_no_genera_cap_fila(client, centre, monkeypatch, cas):
    # Regla (13/12): un grup amagat queda fora del gestor, ni es mostra ni se
    # substitueix. Abans, la classe d'un absent (o d'un vigilant) amb un grup
    # amagat sortia com a fila a Substitucions (també la «sense substitut»)
    from datetime import date

    from database import get_data_db_session
    from substitucions.repositories import SubstitucioRepository

    monkeypatch.setattr(constants, "ORDRE_PRIORITATS", [{"Guàrdia"}])
    monkeypatch.setattr(constants, "PRIORITATS", {"Guàrdia": 1})
    monkeypatch.setattr(constants, "CATEGORIES_ACTIVES", [True])
    _amaga(centre, "3-ESO-A")  # Prof 15 hi fa Anglès a les 10:00
    if cas == "absent":
        _absent(client, "Prof 15")
    else:
        _crea(client, vigilant="Prof 15", hora="10:00")
    for regenerar_tot in (False, True):
        assert client.post(f"{URL_SUBS}/generar", params={"regenerar_tot": regenerar_tot}).status_code == 200
        with get_data_db_session(centre) as db:
            files = [
                s for s in SubstitucioRepository.get_by_date(db, date(2026, 4, 20)) if s.professor_absent == "Prof 15"
            ]
        assert [(s.hora, s.assignatura, s.tipus_absencia) for s in files] == [], regenerar_tot
