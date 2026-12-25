"""L'historial de la quota (candidats desats de cada data i hora i fetes): només
el curs del dia, tots els dies (també el mateix i els futurs); sense cap curs
definit, dos anys enrere. Sempre amb l'índex de la data."""

from datetime import date, timedelta

import pytest
from sqlalchemy import event

from configuracio.repositories import ConfiguracioRepository
from models import Curs, QuotaCandidat, Substitucio
from substitucions.quota import CLAU_DATA_CANVI, data_del_canvi
from substitucions.repositories import HISTORIAL_QUOTA, QuotaCandidatRepository, SubstitucioRepository

DIA = date(2026, 4, 20)  # dilluns


def _fila(db, data, substitut, hora="10:00"):
    db.add(Substitucio(data=data, hora=hora, professor_absent="Prof 1", substitut=substitut, tipus_substitut="G"))


def test_sense_curs_el_limit_es_de_dos_anys():
    assert HISTORIAL_QUOTA == timedelta(days=730)


def test_sense_curs_compta_fins_al_limit_tots_els_dies_i_les_futures(db_session):
    limit = DIA - HISTORIAL_QUOTA
    _fila(db_session, limit - timedelta(days=1), "Prof antic")  # fora del límit
    _fila(db_session, limit, "Prof límit")
    _fila(db_session, DIA, "Prof del dia")
    _fila(db_session, DIA + timedelta(days=1), "Prof futur")
    db_session.commit()

    assert [s for _, _, s in SubstitucioRepository.fetes_del_curs(db_session, DIA)] == [
        "Prof límit",
        "Prof del dia",
        "Prof futur",
    ]


@pytest.mark.parametrize(
    ("llegeix", "taula", "index"),
    [
        (SubstitucioRepository.fetes_del_curs, "substitucions", "idx_substitucions_data"),
        # La clau primària (data, hora, professor) fa d'índex de la data
        (QuotaCandidatRepository.del_curs, "quota_candidats", "sqlite_autoindex_quota_candidats_1"),
    ],
)
def test_la_consulta_fa_servir_l_index_de_la_data(db_session, llegeix, taula, index):
    consultes = []

    def recull(conn, cursor, statement, parameters, context, executemany):
        if f"FROM {taula}" in statement:
            consultes.append((statement, parameters))

    event.listen(db_session.bind, "before_cursor_execute", recull)
    try:
        llegeix(db_session, DIA)
    finally:
        event.remove(db_session.bind, "before_cursor_execute", recull)
    ((statement, parameters),) = consultes
    pla = db_session.connection().exec_driver_sql(f"EXPLAIN QUERY PLAN {statement}", parameters).all()
    # SEARCH: busca per l'interval de l'índex; abans el recorria sencer (SCAN) per ordenar
    assert any(fila[-1].startswith("SEARCH") and index in fila[-1] for fila in pla), pla


def test_amb_curs_candidats_i_fetes_nomes_del_curs_tambe_el_mateix_dia_i_els_futurs(db_session):
    db_session.add(Curs(nom="Curs anterior", data_inici=date(2025, 9, 1), data_fi=date(2026, 3, 31)))
    db_session.add(Curs(nom="Curs del dia", data_inici=date(2026, 4, 1), data_fi=date(2026, 6, 30)))
    dates = [date(2026, 3, 31), date(2026, 4, 1), DIA, DIA + timedelta(days=1), date(2026, 6, 30), date(2026, 7, 1)]
    for d in dates:
        _fila(db_session, d, f"Prof {d.isoformat()}")
        db_session.add(QuotaCandidat(data=d, hora="10:00", professor=f"Prof {d.isoformat()}", activitat="G", pes=2))
    _fila(db_session, DIA, "")  # pendent: no és cap feta
    db_session.commit()

    dins = dates[1:-1]
    assert SubstitucioRepository.fetes_del_curs(db_session, DIA) == [
        (d, "10:00", f"Prof {d.isoformat()}") for d in dins
    ]
    assert QuotaCandidatRepository.del_curs(db_session, DIA) == [
        (d, "10:00", f"Prof {d.isoformat()}", "G", 2) for d in dins
    ]


def test_desar_una_hora_substitueix_nomes_els_candidats_d_aquella_data_i_hora(db_session):
    QuotaCandidatRepository.desa_hora(db_session, DIA, "10:00", [("Prof 1", "G", 1), ("Prof 2", "G", 2)])
    QuotaCandidatRepository.desa_hora(db_session, DIA, "11:00", [("Prof 1", "G", 1)])
    QuotaCandidatRepository.desa_hora(db_session, DIA + timedelta(days=7), "10:00", [("Prof 1", "G", 1)])
    QuotaCandidatRepository.desa_hora(db_session, DIA, "10:00", [("Prof 3", "A", 3)])
    db_session.commit()

    assert QuotaCandidatRepository.del_curs(db_session, DIA) == [
        (DIA, "10:00", "Prof 3", "A", 3),
        (DIA, "11:00", "Prof 1", "G", 1),
        (DIA + timedelta(days=7), "10:00", "Prof 1", "G", 1),
    ]
    # Sense candidats, l'hora queda buida
    QuotaCandidatRepository.desa_hora(db_session, DIA, "10:00", [])
    assert [c[:2] for c in QuotaCandidatRepository.del_curs(db_session, DIA)] == [
        (DIA, "11:00"),
        (DIA + timedelta(days=7), "10:00"),
    ]


@pytest.mark.parametrize(
    ("canvi", "amb_curs", "esperat"),
    [
        (None, True, None),
        ("2026-04-10", True, date(2026, 4, 10)),
        ("2026-03-31", True, None),  # d'un altre curs: aquest es llegeix sense tallar
        ("2026-04-10", False, date(2026, 4, 10)),
        ((DIA - HISTORIAL_QUOTA - timedelta(days=1)).isoformat(), False, None),
    ],
)
def test_la_data_del_canvi_nomes_compta_dins_del_curs_del_dia(db_session, canvi, amb_curs, esperat):
    if amb_curs:
        db_session.add(Curs(nom="Curs del dia", data_inici=date(2026, 4, 1), data_fi=date(2026, 6, 30)))
    if canvi:
        ConfiguracioRepository.desa(db_session, CLAU_DATA_CANVI, canvi)
    assert data_del_canvi(db_session, DIA) == esperat
