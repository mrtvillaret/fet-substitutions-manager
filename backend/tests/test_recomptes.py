"""
Els recomptes (recomptes/services.py), sense BD ni PDF: cada apartat a
partir d'una llista de substitucions.
"""

from datetime import date

from pdf.services import MESOS
from recomptes import services
from substitucions.files import FilaSubstitucio
from vigilancies.files import FilaVigilancia

MESOS_CA = MESOS["ca"]


def _sub(
    data: date, tipus="ABSENCIA", absent="Prof 1", substitut="", grup="1-ESO-A", hora="08:00", assignatura="Català"
):
    return FilaSubstitucio(
        data=data,
        hora=hora,
        professor_absent=absent,
        substitut=substitut,
        grup=grup,
        assignatura=assignatura,
        tipus_absencia=tipus,
    )


def test_una_sola_regla_decideix_quines_files_es_veuen_a_substitucions():
    # La fan servir la pantalla Substitucions i les absències i la cobertura
    # (FUNCIONAMENT.md, apartat 5)
    from substitucions.visibilitat import es_visible_a_substitucions

    alliberats_hora = ["1-ESO-B", "professor:Prof 9"]

    def visible(no_sub=frozenset({"Guàrdia", ""}), **camps):
        return es_visible_a_substitucions(_sub(date(2026, 3, 2), **camps), no_sub, alliberats_hora)

    assert visible()
    assert visible(tipus="SERVEI")
    assert visible(tipus="ENCADENADA")
    assert visible(tipus="VIGILANCIA")
    assert not visible(assignatura="Guàrdia")  # amb grup
    assert not visible(assignatura="Guàrdia", grup="")  # i sense
    assert not visible(assignatura=" Guàrdia ")  # el nom net
    assert not visible(grup="1-ESO-B")  # el grup no tenia classe
    assert not visible(absent="Prof 9")  # el professor estava alliberat
    assert not visible(absent="Prof 9", grup="")  # també a les files sense grup
    # Les hores sense activitat: el buit és un nom més de «No substituir»
    assert not visible(assignatura="", grup="")
    assert not visible(assignatura="  ", grup="")
    assert visible(no_sub=frozenset({"Guàrdia"}), assignatura="", grup="")  # si el centre no el té, es veuen
    # La vigilància d'un vigilant absent es veu sempre: no és una hora de
    # l'horari, i «No substituir» decideix quines hores de l'horari cal cobrir
    assert visible(tipus="VIGILANCIA_ABSENT", assignatura="VIGILÀNCIA", no_sub=frozenset({"VIGILÀNCIA"}))
    assert visible(tipus="VIGILANCIA_ABSENT", absent="Prof 9")


def test_els_informes_nomes_compten_absencies_i_serveis():
    tipus = ["ABSENCIA", "SERVEI", "VIGILANCIA_ABSENT", "VIGILANCIA", "ENCADENADA"]
    subs = [_sub(date(2026, 3, 2), tipus=t, substitut="Prof 5") for t in tipus]

    assert [s.tipus_absencia for s in services.absencies_i_serveis(subs)] == ["ABSENCIA", "SERVEI"]


def test_resum():
    subs = [
        _sub(date(2026, 3, 2), substitut="Prof 5"),
        _sub(date(2026, 3, 2), tipus="SERVEI"),
        _sub(date(2026, 3, 3), tipus="SERVEI", substitut="Prof 6"),
    ]

    assert services.resum(subs, total_baixes=2) == {
        "total_absencies": 1,
        "total_serveis": 2,
        "total_baixes": 2,
        "total_substitucions": 2,
        "total_necessiten": 3,
        "cobertura_pct": 2 / 3 * 100,
        "dies_actius": 2,
    }
    assert services.resum([], total_baixes=0)["cobertura_pct"] == 0


def test_per_mes_per_ordre():
    subs = [
        _sub(date(2026, 3, 2), substitut="Prof 5"),
        _sub(date(2026, 2, 27), tipus="SERVEI"),
    ]

    assert services.per_mes(subs, MESOS_CA) == [
        {"mes": "Febrer 2026", "absencies": 0, "serveis": 1, "substitucions": 0, "cobertura": 0},
        {"mes": "Març 2026", "absencies": 1, "serveis": 0, "substitucions": 1, "cobertura": 100.0},
    ]


def test_la_cobertura_de_cada_mes_es_com_la_global():
    subs = [
        _sub(date(2026, 3, 2), substitut="Prof 5"),
        _sub(date(2026, 3, 3), tipus="SERVEI", substitut="Prof 6"),
        _sub(date(2026, 3, 4)),
        _sub(date(2026, 3, 5), tipus="SERVEI"),
    ]

    (marc,) = services.per_mes(subs, MESOS_CA)

    assert marc["substitucions"] == 2
    assert marc["cobertura"] == 2 / 4 * 100 == services.resum(subs, total_baixes=0)["cobertura_pct"]


def test_la_cobertura_de_vigilancia_compara_data_hora_i_professor():
    data = date(2026, 3, 2)
    substitucions = [
        _sub(data, tipus="VIGILANCIA_ABSENT", substitut="Prof 5", grup=""),
        _sub(data, tipus="ABSENCIA", absent="Prof 2"),
    ]
    vigilancies = [
        FilaVigilancia(data=data, hora="08:00", vigilant="Prof 1"),
        FilaVigilancia(data=data, hora="08:00", vigilant="Prof 2"),
        FilaVigilancia(data=data, hora="09:00", vigilant="Prof 1"),
        FilaVigilancia(data=date(2026, 3, 3), hora="08:00", vigilant="Prof 1"),
    ]

    assert services.vigilancies_per_resultat(vigilancies, substitucions) == {
        "total": 4,
        "vigilant": 2,
        "substitut": 1,
        "descobertes": 1,
        "cobertes": 3,
        "percentatge": 75.0,
        "dies": 2,
        "fetes_per_professor": {"Prof 1": 2},
    }


def test_professors_de_mes_a_menys_i_els_empats_per_ordre_alfabetic():
    subs = [
        _sub(date(2026, 3, 2), absent="Prof 2", substitut="Prof 7"),
        _sub(date(2026, 3, 2), absent="Prof 1", tipus="SERVEI", substitut="Prof 8"),
        _sub(date(2026, 3, 3), absent="Prof 1", substitut=" Prof 8 "),
        _sub(date(2026, 3, 4), absent=""),
    ]

    assert services.professors_absencies(subs) == [
        {"nom": "Prof 1", "absencies": 1, "serveis": 1, "total": 2},
        {"nom": "Prof 2", "absencies": 1, "serveis": 0, "total": 1},
    ]
    assert services.professors_substitucions(subs) == [{"nom": "Prof 8", "total": 2}, {"nom": "Prof 7", "total": 1}]


def test_per_dia_i_hora_amb_l_hora_normalitzada():
    subs = [
        _sub(date(2026, 3, 2), hora="9:00", substitut="Prof 5"),  # dilluns
        _sub(date(2026, 3, 2), hora="09:00"),
        _sub(date(2026, 3, 4), hora=""),  # dimecres
    ]

    per_hora, per_dia_hora = services.per_dia_i_hora(subs)

    assert per_hora == {
        "09:00": {"absencies": 2, "substitucions": 1},
        "Desconeguda": {"absencies": 1, "substitucions": 0},
    }
    assert per_dia_hora == {
        (0, "09:00"): {"absencies": 2, "substitucions": 1},
        (2, "Desconeguda"): {"absencies": 1, "substitucions": 0},
    }


def test_impacte_per_grup_sense_nivells_i_en_l_ordre_de_substitucions():
    subs = [
        _sub(date(2026, 3, 2), grup="2-ESO-A"),
        _sub(date(2026, 3, 2), grup="1-BAT-A", substitut="Prof 5"),
        _sub(date(2026, 3, 2), grup="1-BAT-A"),
        _sub(date(2026, 3, 2), grup="ALTRE"),
        _sub(date(2026, 3, 2), grup="-"),
        _sub(date(2026, 4, 1), grup="1-BAT-A"),  # abril no és als mesos: no hi surt per mes
    ]
    mesos = ["Març 2026"]

    grups = services.impacte_per_grup(subs, mesos, MESOS_CA)

    assert "per_nivell" not in grups
    assert "ordre_nivells" not in grups
    assert grups["per_grup_mes"] == {
        "2-ESO-A": {"Març 2026": 1},
        "1-BAT-A": {"Març 2026": 2},
        "ALTRE": {"Març 2026": 1},
    }
    assert [g["nom"] for g in grups["grups_ordenats"]] == ["ALTRE", "1-BAT-A", "2-ESO-A"]
    assert all("nivell" not in g for g in grups["grups_ordenats"])


def test_els_empats_dels_rankings_van_per_ordre_alfabetic_natural():
    subs = [
        _sub(date(2026, 3, 2), absent=a, substitut=f"Prof {n}")
        for a, n in (("Prof 10", 10), ("Prof 2", 7), ("Àlex", 2))
    ]

    assert [p["nom"] for p in services.professors_absencies(subs)] == ["Àlex", "Prof 2", "Prof 10"]
    assert [p["nom"] for p in services.professors_substitucions(subs)] == ["Prof 2", "Prof 7", "Prof 10"]


def test_el_desplegable_compta_cada_substitut_per_franja_de_la_setmana_i_en_total():
    fetes = [
        _sub(date(2026, 3, 2), substitut="Prof 5", hora="08:00"),  # dilluns
        _sub(date(2026, 3, 9), substitut="Prof 5", hora=" 08:00 ", tipus="ENCADENADA"),  # dilluns
        _sub(date(2026, 3, 10), substitut="Prof 5", hora="08:00"),  # dimarts
        _sub(date(2026, 3, 2), substitut="Prof 6", hora="10:00", tipus="VIGILANCIA"),
    ]

    per_franja, total = services.fetes_per_substitut(fetes)

    assert per_franja[("Prof 5", 0, "08:00")] == 2
    assert per_franja[("Prof 5", 1, "08:00")] == 1
    assert per_franja[("Prof 6", 0, "10:00")] == 1
    assert total == {"Prof 5": 3, "Prof 6": 1}


# Codex V15: Estadístiques donava per cobertes vigilàncies que la revisió veu descobertes
D_V15 = date(2026, 4, 20)


def _vigilant_absent(substitut="Prof 3", grup="1-ESO-A", aula="A1"):
    return [
        FilaSubstitucio(data=D_V15, hora="10:00", professor_absent="Prof 15", tipus_absencia="ABSENCIA"),
        FilaSubstitucio(
            data=D_V15,
            hora="10:00",
            professor_absent="Prof 15",
            tipus_absencia="VIGILANCIA_ABSENT",
            grup=grup,
            aula=aula,
            substitut=substitut,
        ),
    ]


def test_dues_vigilancies_simultanies_d_un_vigilant_absent_amb_una_sola_cobertura():
    vigs = [
        FilaVigilancia(data=D_V15, hora="10:00", vigilant="Prof 15", grups="1-ESO-A", aula="A1"),
        FilaVigilancia(data=D_V15, hora="10:00", vigilant="Prof 15", grups="1-ESO-B", aula="A2"),
    ]
    r = services.vigilancies_per_resultat(vigs, _vigilant_absent())
    assert (r["substitut"], r["descobertes"]) == (1, 1)


def test_un_substitut_absent_no_cobreix_la_vigilancia():
    vigs = [FilaVigilancia(data=D_V15, hora="10:00", vigilant="Prof 15", grups="1-ESO-A", aula="A1")]
    absent = FilaSubstitucio(data=D_V15, hora="10:00", professor_absent="Prof 3", tipus_absencia="ABSENCIA")
    r = services.vigilancies_per_resultat(vigs, [*_vigilant_absent(), absent])
    assert (r["substitut"], r["descobertes"]) == (0, 1)
    # Sense grup ni aula a la fila de vigilant absent, cobreix (com a la revisió)
    r = services.vigilancies_per_resultat(vigs, _vigilant_absent(grup="", aula=""))
    assert (r["substitut"], r["descobertes"]) == (1, 0)
