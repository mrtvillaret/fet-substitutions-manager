"""Migració de l'«últim professor» a la llista de docents que no surten al gestor (migracions/docents_fora.py)."""

import json
from datetime import date
from pathlib import Path

from suport_noms import unic

from configuracio.repositories import ConfiguracioRepository
from database import get_data_db_session, get_data_dir_for_institucio
from horari.repositories import XMLVersionRepository
from migracions.docents_fora import migra


def _xml(*noms):
    return "<Teachers_Timetable>" + "".join(f'<Teacher name="{n}"/>' for n in noms) + "</Teachers_Timetable>"


def test_els_de_despres_de_l_ultim_professor_queden_fora_en_totes_les_versions():
    centre = f"migra_{unic()}"
    carpeta = Path(get_data_dir_for_institucio(centre))
    alie = Path(get_data_dir_for_institucio(f"{centre}_alie")) / "alie.xml"
    alie.parent.mkdir(exist_ok=True)
    alie.write_text(_xml("Tall", "D'un altre centre"), encoding="utf-8")
    versions = [
        ("A", " B", "Tall", "X", "Y"),
        ("A", "Tall", "Z", "X"),
        ("Y", "Tall", "Z"),  # Y ha estat a banda i banda: es queda al gestor
        ("A", "W"),  # sense l'últim professor es llegia sencer: no diu res de W
    ]
    with get_data_db_session(centre) as db:
        ConfiguracioRepository.set(db, "ultim_professor_subs", "Tall")
        for i, noms in enumerate(versions):
            (carpeta / f"v{i}.xml").write_text(_xml(*noms), encoding="utf-8")
            XMLVersionRepository.create(db, f"v{i}.xml", date(2026, 1, 1 + i))
        XMLVersionRepository.create(db, "esborrat.xml", date(2026, 2, 1))
        XMLVersionRepository.create(db, str(alie), date(2026, 2, 2))
        db.commit()
    bd = carpeta / "gestor.db"

    recompte = {"horaris": 4, "sense fitxer": 2, "fora": 2, "a banda i banda": 1}
    assert migra(bd, aplica=False) == recompte
    assert not list(carpeta.glob("*.abans-*"))
    assert migra(bd, aplica=True) == recompte
    assert len(list(carpeta.glob("*.abans-docents-fora-*"))) == 1
    with get_data_db_session(centre) as db:
        assert ConfiguracioRepository.docents_fora(db) == ["X", "Z"]
        assert ConfiguracioRepository.get(db, "ultim_professor_subs") is None
        # Una llista desada des de la pantalla abans de migrar es respecta
        ConfiguracioRepository.set(db, "ultim_professor_subs", "Tall")
        ConfiguracioRepository.set(db, "docents_fora", json.dumps(["A"]))
        db.commit()
    migra(bd, aplica=True)
    with get_data_db_session(centre) as db:
        assert ConfiguracioRepository.docents_fora(db) == ["A"]
