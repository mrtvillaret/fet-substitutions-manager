"""La quota per oportunitats: repartiment de les parts, saldo per franja i
categoria, desempats i atzar reproduïble (casos inventats)."""

import random
from collections import Counter
from datetime import date, timedelta
from fractions import Fraction as F

import pytest

from config import constants
from substitucions import assignacio
from substitucions.quota import SaldoQuota, repartiment

DILLUNS = date(2026, 9, 7)  # el dia que es genera; l'historial, els dilluns d'abans
TIPUS = {1: "B", 3: "A", 9: "C"}


@pytest.fixture(autouse=True)
def prioritats(monkeypatch):
    monkeypatch.setattr(constants, "PRIORITATS", {"A": 3, "B": 1, "C": 9})
    monkeypatch.setattr(constants, "ORDRE_PRIORITATS", [{"A", "B", "C"}, {"alliberat"}])
    monkeypatch.setattr(constants, "CATEGORIES_ACTIVES", [True, True])


def _candidats(pesos, primer=0):
    return [(f"Prof {i}", TIPUS[pes], TIPUS[pes]) for i, pes in enumerate(pesos, start=primer)]


def _setmana(n):
    return DILLUNS - timedelta(weeks=1000 - n)


def _simula(quota, setmanes, candidats_de, rng=None, hora="10:00", k=1):
    """Cada setmana k substitucions a la franja: el motor les tria alhora i el
    dia queda a l'historial (candidats i fetes). Retorna els triats, en ordre."""
    triats = []
    for n in range(setmanes):
        candidats = candidats_de(n)
        dels_dia = [p for p, _, _ in assignacio.escull_candidats_amb_quota(candidats, quota, hora, k, rng)]
        # La setmana següent a l'última de l'historial (cada setmana algú la fa)
        quota.registra(
            max(quota.ultima.values(), default=_setmana(0)) + timedelta(weeks=1),
            hora,
            [(p, t, assignacio.pes_de(t)) for p, t, _ in candidats],
            Counter(dels_dia),
        )
        triats += dels_dia
    return triats


def _saldo(quota, professor, tipus="A", hora="10:00"):
    return quota.saldo(quota.clau(hora, tipus, professor))


@pytest.mark.parametrize(
    ("pesos", "k", "parts"),
    [
        ([3, 3, 1], 1, [F(3, 7), F(3, 7), F(1, 7)]),
        ([3, 3, 1], 2, [F(6, 7), F(6, 7), F(2, 7)]),
        ([9, 1, 1], 2, [1, F(1, 2), F(1, 2)]),  # el de pes 9 arriba a 1 i la resta es reparteix
        ([9, 3, 1], 2, [1, F(3, 4), F(1, 4)]),
        ([3, 1], 2, [1, 1]),  # k ≥ n: tothom 1, neutre
        ([3, 1], 5, [1, 1]),
        ([3, 1], 0, [0, 0]),
        ([], 1, []),
    ],
)
def test_repartiment_omple_per_nivells_i_suma_k(pesos, k, parts):
    assert repartiment(pesos, k) == parts
    assert sum(parts) == min(k, len(pesos))


def test_amb_pesos_iguals_alternen_en_roda():
    triats = _simula(SaldoQuota(DILLUNS), 30, lambda n: _candidats([3, 3, 3]), rng=random.Random(1))
    # Els tres primers, a l'atzar; després es repeteix el mateix ordre (qui fa més temps que no l'ha feta)
    assert sorted(triats[:3]) == ["Prof 0", "Prof 1", "Prof 2"]
    assert triats == triats[:3] * 10


@pytest.mark.parametrize("k", [1, 2])
@pytest.mark.parametrize("llavor", range(20))
def test_amb_pesos_diferents_el_repartiment_es_exacte_cada_cicle_i_el_saldo_no_passa_d_1(llavor, k):
    # k = 2: dues substitucions alhora cada setmana, triades conjuntament
    quota = SaldoQuota(DILLUNS)
    candidats = _candidats([3, 3, 1])
    triats = []
    for cicle in range(10):
        triats += _simula(quota, 7, lambda n: candidats, rng=random.Random(llavor * 100 + cicle), k=k)
        assert Counter(triats) == {
            "Prof 0": 3 * k * (cicle + 1),
            "Prof 1": 3 * k * (cicle + 1),
            "Prof 2": k * (cicle + 1),
        }
        for professor, tipus, _ in candidats:
            assert abs(_saldo(quota, professor, tipus)) < 1


class AtzarProhibit:
    def choices(self, *args, **kwargs):
        raise AssertionError("No calia desempatar")


@pytest.mark.parametrize("k", [2, 3])
def test_tantes_substitucions_com_candidats_o_mes_les_fan_tots_i_es_neutre(k):
    quota = SaldoQuota(DILLUNS)
    candidats = _candidats([3, 1])
    assert assignacio.escull_candidats_amb_quota(candidats, quota, "10:00", k, AtzarProhibit()) == candidats
    assert _simula(quota, 3, lambda n: candidats, k=k) == ["Prof 0", "Prof 1"] * 3
    assert [_saldo(quota, p, t) for p, t, _ in candidats] == [0, 0]


def test_dues_alhora_es_reparteixen_conjuntament_no_una_darrere_l_altra():
    # Pesos 3, 3, 1 i dues substitucions: parts 6/7, 6/7 i 2/7, i les fan els dos
    # de pes 3 sense sorteig. Triant-les d'una en una, la primera seria un empat
    # entre els dos (3/7 cadascun) que hauria de resoldre l'atzar.
    candidats = _candidats([3, 3, 1])
    assert (
        assignacio.escull_candidats_amb_quota(candidats, SaldoQuota(DILLUNS), "10:00", 2, AtzarProhibit())
        == (candidats[:2])
    )


def test_la_categoria_prioritaria_s_omple_primer_i_la_resta_passa_a_la_seguent():
    a, b = ("Prof 0", "A", "A"), ("Prof 1", "A", "A")
    c, d = ("Prof 5", "alliberat", "tenia classe"), ("Prof 6", "alliberat", "tenia classe")
    quota = SaldoQuota(DILLUNS)
    # Prof 5 ja ho ha fet: Prof 6 té més saldo a la categoria dels alliberats
    quota.registra(_setmana(1), "10:00", [("Prof 5", "alliberat", 1), ("Prof 6", "alliberat", 1)], Counter(["Prof 5"]))
    tria = assignacio.CandidateValidator(rng=AtzarProhibit(), quota=quota).tria
    per_categoria = {0: [a, b], 1: [c, d]}
    assert tria(per_categoria, set(), "10:00", 3) == [a, b, d]
    # Una tria posterior a la mateixa hora: només entre els que queden lliures
    assert tria(per_categoria, {"Prof 0", "Prof 1", "Prof 6"}, "10:00", 1) == [c]
    assert tria(per_categoria, set(), "10:00", 5) == [a, b, d, c]


def test_un_sol_candidat_es_neutre():
    quota = SaldoQuota(DILLUNS)
    assert _simula(quota, 5, lambda n: _candidats([1])) == ["Prof 0"] * 5
    assert _saldo(quota, "Prof 0", "B") == 0


def test_qui_deixa_de_ser_candidat_no_acumula_i_en_tornar_no_fa_allau():
    quota = SaldoQuota(DILLUNS)
    tots = _candidats([3, 3, 1])
    _simula(quota, 14, lambda n: tots, rng=random.Random(7))
    abans = _saldo(quota, "Prof 2", "B")
    # Una baixa de 20 setmanes: no hi és, i no se li apunta cap part
    _simula(quota, 20, lambda n: tots[:2], rng=random.Random(8))
    assert _saldo(quota, "Prof 2", "B") == abans
    triats = _simula(quota, 21, lambda n: tots, rng=random.Random(9))
    assert all(not (a == b == "Prof 2") for a, b in zip(triats, triats[1:], strict=False))
    assert triats.count("Prof 2") == 3


def test_desempats_temps_sense_cobrir_la_franja_saldo_global_i_atzar_ponderat():
    a, b = ("Prof 0", "A", "A"), ("Prof 1", "A", "A")

    def dia(n, hora, fet):
        return (_setmana(n), hora, [("Prof 0", "A", 3), ("Prof 1", "A", 3)], Counter({fet: 1}))

    # 1) mateix saldo: qui fa més temps que no ha cobert la franja
    quota = SaldoQuota(DILLUNS)
    for args in (dia(1, "10:00", "Prof 1"), dia(2, "10:00", "Prof 0")):
        quota.registra(*args)
    assert _saldo(quota, "Prof 0") == _saldo(quota, "Prof 1") == 0
    assert assignacio.escull_candidat_amb_quota([a, b], quota, "10:00", None) == b
    # 2) cap dels dos l'ha coberta mai: el saldo global (altres franges) més alt
    quota = SaldoQuota(DILLUNS)
    quota.registra(*dia(1, "11:00", "Prof 0"))
    assert assignacio.escull_candidat_amb_quota([a, b], quota, "10:00", None) == b

    # 3) tot igual: l'atzar, ponderat pel pes
    class Atzar:
        def choices(self, poblacio, *, weights, k):
            assert (poblacio, weights, k) == ([a, ("Prof 2", "B", "B")], [3, 1], 1)
            return [poblacio[-1]]

    candidats = [a, ("Prof 2", "B", "B")]
    quota = SaldoQuota(DILLUNS)
    quota.registra(_setmana(1), "10:00", [("Prof 0", "A", 3), ("Prof 2", "B", 1)], Counter())
    # Sense cap feta, k = 0: ningú no acumula part i la d'avui fa guanyar el de més pes
    assert assignacio.escull_candidat_amb_quota(candidats, quota, "10:00", Atzar()) == a
    quota.parts[quota.clau("10:00", "B", "Prof 2")] += F(1, 2)  # mateix saldo + part d'avui
    assert assignacio.escull_candidat_amb_quota(candidats, quota, "10:00", Atzar()) == candidats[-1]
    assert assignacio.escull_candidat_amb_quota([], quota, "10:00", Atzar()) is None


def test_el_saldo_es_per_franja_i_categoria_amb_el_pes_desat_i_sense_el_dia_que_es_genera(monkeypatch):
    candidats = [(d, "10:00", "Prof 0", "A", 1) for d in (_setmana(1), DILLUNS)]
    candidats += [(_setmana(1), "10:00", "Prof 1", "A", 3)]
    fetes = [(_setmana(1), "10:00", "Prof 0"), (DILLUNS, "10:00", "Prof 0"), (_setmana(1), "10:00", "Prof 9")]
    quota = SaldoQuota(DILLUNS, candidats, fetes)
    # Pes desat 1 i 3 (no el de Prioritats d'ara): parts 1/4 i 3/4; la feta del dia que es genera no hi és
    assert _saldo(quota, "Prof 0") == F(1, 4) - 1
    assert _saldo(quota, "Prof 1") == F(3, 4)
    # Prof 9 no era candidat (triat a mà): no toca cap saldo ni la k de l'hora
    assert quota.globals.get("Prof 9") is None
    # Una altra hora, un altre dia de la setmana o una altra categoria: saldo zero
    assert _saldo(quota, "Prof 0", hora="11:00") == 0
    assert _saldo(SaldoQuota(DILLUNS + timedelta(days=1), candidats, fetes), "Prof 0") == 0
    assert _saldo(quota, "Prof 0", "alliberat") == 0
    # La categoria es calcula en llegir, amb les Prioritats actuals
    monkeypatch.setattr(constants, "ORDRE_PRIORITATS", [{"alliberat"}, {"A", "B", "C"}])
    assert SaldoQuota(DILLUNS, candidats, fetes).saldo((0, "10:00", 1, "Prof 1")) == F(3, 4)


def test_una_tria_a_ma_d_una_categoria_inferior_es_reparteix_dins_la_inferior():
    # Cas acceptat: si a mà es tria un alliberat (categoria 1) amb candidats lliures de la
    # categoria 0, la part es reparteix entre els de la 1 i la categoria 0 no n'acumula cap.
    quota = SaldoQuota(DILLUNS)
    candidats = [("Prof 0", "A", 3), ("Prof 1", "A", 3), ("Prof 5", "alliberat", 1), ("Prof 6", "alliberat", 1)]
    quota.registra(_setmana(1), "10:00", candidats, Counter({"Prof 5": 1}))
    assert [_saldo(quota, p) for p in ("Prof 0", "Prof 1")] == [0, 0]
    assert [_saldo(quota, p, "alliberat") for p in ("Prof 5", "Prof 6")] == [F(-1, 2), F(1, 2)]


def test_una_categoria_prioritaria_amb_saldo_negatiu_continua_guanyant(monkeypatch):
    monkeypatch.setattr(constants, "ORDRE_PRIORITATS", [{"A"}, {"B"}])
    quota = SaldoQuota(DILLUNS)
    quota.registra(_setmana(1), "10:00", [("Prof 0", "A", 3)], Counter({"Prof 0": 3}))
    gestor = assignacio.GestorSubstitucions(None, None, None, no_substituir=frozenset())
    gestor.validator = assignacio.CandidateValidator(quota=quota)
    alta = ("Prof 0", "A", "A")
    baixa = ("Prof 1", "B", "B")
    assert gestor._escollir_candidats({0: [alta], 1: [baixa]}, set(), "10:00", 1) == [alta]


def test_les_millores_finals_trien_pel_saldo_dins_la_categoria_superior(monkeypatch):
    from types import SimpleNamespace

    from substitucions.files import FilaSubstitucio
    from substitucions.prioritat import MillorsSubstituts

    monkeypatch.setattr(constants, "ORDRE_PRIORITATS", [{"A", "B"}, {"C"}])
    quota = SaldoQuota(DILLUNS)
    # Prof 0 i Prof 1 ja ho han fet; Prof 2 (pes 1) té saldo positiu
    quota.registra(
        _setmana(1),
        "10:00",
        [("Prof 0", "A", 3), ("Prof 1", "A", 3), ("Prof 2", "B", 1)],
        Counter(["Prof 0", "Prof 1"]),
    )
    candidats = _candidats([3, 3, 1])
    disponibles = SimpleNamespace(get_tots_disponibles=lambda *args: candidats)
    dia = SimpleNamespace(files=[], nom_del_dia="Dilluns", alliberats={}, absents_per_hora={}, vigilants_per_hora={})

    motor = assignacio.GestorSubstitucions(None, None, None, no_substituir=frozenset())
    millors = MillorsSubstituts(dia, (motor, None, disponibles, None), rng=random.Random(1), quota=quota)
    # Cap categoria superior a A: no hi ha millora
    assert millors.millor(FilaSubstitucio(hora="10:00", substitut="Prof 0", tipus_substitut="disponible (A)")) is None
    millor = millors.millor(FilaSubstitucio(hora="10:00", substitut="Prof 90", tipus_substitut="disponible (C)"))
    assert millor[:3] == candidats[2]


def test_el_saldo_dels_dies_d_abans_del_canvi_es_talla_a_1_i_el_d_endavant_no():
    candidats = [("Prof 0", "A", 3), ("Prof 1", "A", 3), ("Prof 2", "B", 1)]
    canvi = _setmana(8)
    # Set setmanes abans del canvi, totes de Prof 0 (parts 3/7, 3/7 i 1/7 cada setmana)
    historial = [(_setmana(n), "10:00", *c) for n in range(1, 8) for c in candidats]
    fetes = [(_setmana(n), "10:00", "Prof 0") for n in range(1, 8)]
    # Del canvi endavant, dues setmanes de Prof 1
    historial += [(_setmana(n), "10:00", *c) for n in (8, 9) for c in candidats]
    fetes += [(_setmana(n), "10:00", "Prof 1") for n in (8, 9)]

    sense_tall = SaldoQuota(DILLUNS, historial, fetes)
    assert [_saldo(sense_tall, p, t) for p, t, _ in candidats] == [F(27, 7) - 7, F(27, 7) - 2, F(9, 7)]

    quota = SaldoQuota(DILLUNS, historial, fetes, canvi)
    # Abans: −4, +3 i +1 → −1, +1 i +1; endavant, sense tallar: +6/7, 6/7 − 2 i +2/7
    assert [_saldo(quota, p, t) for p, t, _ in candidats] == [F(-1) + F(6, 7), F(1) + F(6, 7) - 2, F(1) + F(2, 7)]
    assert quota.globals["Prof 0"] == F(-1) + F(6, 7)
    # L'última vegada, la real
    assert quota.ultima[quota.clau("10:00", "A", "Prof 0")] == _setmana(7)
    assert quota.ultima[quota.clau("10:00", "A", "Prof 1")] == _setmana(9)


@pytest.mark.parametrize("pes", [None, 0, -2])
def test_un_pes_nul_zero_o_negatiu_compta_com_1(monkeypatch, pes):
    monkeypatch.setattr(constants, "PRIORITATS", {"A": pes, "B": 1, "Positiu": 3})
    assert assignacio.pes_de("A") == 1
    assert assignacio.pes_de("sense pes") == 1
    assert assignacio.pes_de("B") == 1

    candidats = [("Prof 1", "alliberat", "tenia classe"), ("Prof 2", "A", ""), ("Prof 3", "B", "")]

    class AtzarPonderat:
        def choices(self, poblacio, *, weights, k):
            assert (poblacio, weights, k) == (candidats, [1, 1, 1], 1)
            return [poblacio[-1]]

    assert assignacio.escull_candidat_amb_quota(candidats, SaldoQuota(), "09:00", AtzarPonderat()) == candidats[-1]
    assert assignacio.escull_candidat_amb_quota(candidats[:1], SaldoQuota(), "09:00", AtzarPonderat()) == candidats[0]


def test_el_pes_configurat_es_fa_servir_tal_qual():
    assert [assignacio.pes_de(tipus) for tipus in ("A", "B", "C")] == [3, 1, 9]
