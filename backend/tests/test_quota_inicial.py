"""L'ordre del saldo inicial de la quota, amb centres temporals."""

from datetime import date

from sqlalchemy import text
from suport_api import nova_institucio

import database
from configuracio.repositories import ConfiguracioRepository
from scripts.quota_inicial import main
from substitucions.quota import CLAU_DATA_CANVI
from substitucions.repositories import QuotaCandidatRepository, SubstitucioRepository

CANVI = date(2026, 4, 20)  # dilluns
ABANS = [date(2026, 4, 6), date(2026, 4, 13)]
GENERAT = date(2026, 4, 27)


def _cobreix(db, data, substitut):
    SubstitucioRepository.create(
        db,
        {
            "data": data,
            "hora": "10:00",
            "professor_absent": "Prof 1",
            "assignatura": "E.F.",
            "substitut": substitut,
            "tipus_substitut": "disponible (Guàrdia)",
            "tipus_absencia": "ABSENCIA",
        },
    )


def test_recompte_sense_escriure_i_aplica_amb_copia(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(database, "DATA_BASE_DIR", tmp_path)
    centre = nova_institucio(amb_xml=True, prioritats=[("Candidats", [("Guàrdia", 3), ("Pares", 1)])])
    sense_horari = nova_institucio()
    with database.get_data_db_session(centre) as db:
        # Dos dilluns abans del canvi, tots dos de Prof 3, i un ja generat d'endavant
        for data in ABANS:
            _cobreix(db, data, "Prof 3")
        _cobreix(db, GENERAT, "Prof 21")
        db.commit()
    with database.get_data_db_session(sense_horari) as db:
        _cobreix(db, ABANS[0], "Prof 3")
        db.commit()

    centres = sorted((centre, sense_horari))
    camins = [tmp_path / nom / "gestor.db" for nom in centres]
    abans = [cami.read_bytes() for cami in camins]
    assert main(["--recompte", "--data", CANVI.isoformat()]) == 0
    linies = dict(zip(centres, capsys.readouterr().out.splitlines(), strict=True))
    # Disponibles de dilluns a les 10:00: tres de guàrdia (pes 3) i un de Pares (pes 1)
    # en una categoria. Prof 3: 2 · 3/10 − 2 = −1,40 → es tallaria per baix; Prof 37 i
    # els altres dos de guàrdia (+0,6 i +0,2) no.
    ordinal = {nom: i for i, nom in enumerate(centres, 1)}
    assert linies[centre] == (
        f"centre {ordinal[centre]}: dates 3, sense horari 0, hores 3, candidats 12, saldos d'abans del canvi 4, "
        "tallats per dalt 0, per baix 1, |saldo| màxim 1.40"
    )
    assert linies[sense_horari] == (
        f"centre {ordinal[sense_horari]}: dates 1, sense horari 1, hores 0, candidats 0, saldos d'abans del canvi 0, "
        "tallats per dalt 0, per baix 0, |saldo| màxim 0.00"
    )
    assert [cami.read_bytes() for cami in camins] == abans

    assert main(["--aplica", "--data", CANVI.isoformat()]) == 0
    assert all(len(list(cami.parent.glob("gestor.db.abans-quota-inicial-*"))) == 1 for cami in camins)
    with database.get_data_db_session(centre) as db:
        desats = QuotaCandidatRepository.del_curs(db, CANVI)
        assert sorted({(d, hora) for d, hora, *_ in desats}) == [(d, "10:00") for d in [*ABANS, GENERAT]]
        assert {(p, a, pes) for d, _, p, a, pes in desats if d == GENERAT} == {
            ("Prof 3", "Guàrdia", 3),
            ("Prof 21", "Guàrdia", 3),
            ("Prof 28", "Guàrdia", 3),
            ("Prof 37", "Pares", 1),
        }
        assert ConfiguracioRepository.get(db, CLAU_DATA_CANVI) == CANVI.isoformat()

    # Tornar-la a aplicar no mou la data del canvi
    assert main(["--aplica", "--data", "2026-05-04"]) == 0
    with database.get_data_db_session(centre) as db:
        assert ConfiguracioRepository.get(db, CLAU_DATA_CANVI) == CANVI.isoformat()


def test_sense_la_taula_dels_candidats_diu_que_cal_migrar_primer(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(database, "DATA_BASE_DIR", tmp_path)
    centre = nova_institucio(amb_xml=True)
    with database.get_data_db_session(centre) as db:
        _cobreix(db, ABANS[0], "Prof 3")
        db.execute(text("DROP TABLE quota_candidats"))  # com una BD encara a la 0008
        db.commit()
    assert main(["--recompte", "--data", CANVI.isoformat()]) == 1
    assert capsys.readouterr().err.splitlines() == [
        "centre 1: error en processar la base de dades (OperationalError).",
        "Falta alguna taula: cal migrar primer (scripts.migra_esquemes).",
    ]
