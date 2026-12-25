"""Migració 0006: fora professors_baixa.motiu (minimització de dades; BD inventades).

La columna s'esborra amb el que hi hagués; la resta de columnes i files de la
taula, i la resta de la BD, no canvien."""

import sqlite3

import pytest
from alembic import command
from sqlalchemy import create_engine
from suport_schema_history import preserved_rows

from schema_migrations.runner import alembic_config, database_state, initialize_database
from schema_migrations.schema import (
    BASE_REVISION,
    CURRENT_REVISION,
    LEGACY_REVISION,
    create_base,
    current_signature,
    schema_signature,
)
from scripts.migra_esquemes import main

ABSENCIES = [
    (1, "Prof 1", "2026-03-02", "2026-03-06", "text inventat"),
    (2, "Prof 2", "2026-04-01", "2026-04-01", ""),
    (3, "Prof 3", "2026-05-04", "2026-05-08", None),
]


def bd_a_la_0005(path, kind="data"):
    """Esquema de la 0005 estampat, amb absències cobertes inventades (amb motiu)."""
    engine = create_engine(f"sqlite:///{path}")
    with engine.connect() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        create_base(connection, kind)
        config = alembic_config(connection, kind)
        command.stamp(config, BASE_REVISION)
        command.upgrade(config, LEGACY_REVISION)
        if kind == "auth":
            connection.exec_driver_sql(
                "INSERT INTO users (username, password_hash, institucio) VALUES ('prova', 'hash', 'centre_prova')"
            )
        else:
            connection.exec_driver_sql(
                "INSERT INTO professors_baixa (id, professor, data_inici, data_final, motiu) VALUES (?, ?, ?, ?, ?)",
                ABSENCIES,
            )
            connection.exec_driver_sql("INSERT INTO configuracio (clau, valor) VALUES ('prova', 'conserva')")
        connection.commit()
    engine.dispose()


def test_la_0006_esborra_el_motiu_i_conserva_la_resta(tmp_path):
    path = tmp_path / "centre.db"
    bd_a_la_0005(path)
    abans = preserved_rows(path)
    copies = tmp_path / "copies"
    assert main(["--comprova", "--data", str(path)]) == 0
    assert main(["--aplica", "--data", str(path), "--backup-dir", str(copies)]) == 0
    # La còpia és la BD d'abans, sencera (amb el motiu).
    assert preserved_rows(next(copies.glob("*.db"))) == abans
    despres = preserved_rows(path)
    assert {k: v for k, v in despres.items() if k != "professors_baixa"} == {
        k: v for k, v in abans.items() if k != "professors_baixa"
    }
    with sqlite3.connect(path) as connection:
        columnes = [r[1] for r in connection.execute("PRAGMA table_info(professors_baixa)")]
        assert columnes == ["id", "professor", "data_inici", "data_final", "created_at", "updated_at"]
        assert connection.execute(
            "SELECT id, professor, data_inici, data_final FROM professors_baixa ORDER BY id"
        ).fetchall() == [fila[:4] for fila in ABSENCIES]
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == CURRENT_REVISION
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    engine = create_engine(f"sqlite:///{path}")
    with engine.connect() as connection:
        assert schema_signature(connection) == current_signature("data")
        assert database_state(connection, "data") == "vigent"
    engine.dispose()
    # Idempotent: tornar-la a aplicar no toca ni un byte ni fa cap còpia nova.
    migrada = path.read_bytes()
    assert main(["--aplica", "--data", str(path), "--backup-dir", str(copies)]) == 0
    initialize_database(create_engine(f"sqlite:///{path}"), "data")
    assert path.read_bytes() == migrada
    assert len(list(copies.glob("*.db"))) == 1


def test_a_la_bd_d_usuaris_nomes_canvia_la_versio(tmp_path):
    path = tmp_path / "auth.db"
    bd_a_la_0005(path, kind="auth")
    abans = preserved_rows(path)
    assert main(["--aplica", "--auth", str(path), "--backup-dir", str(tmp_path / "copies")]) == 0
    assert preserved_rows(path) == abans
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == CURRENT_REVISION


def test_el_backend_no_arrenca_amb_la_0006_pendent(tmp_path):
    path = tmp_path / "centre.db"
    bd_a_la_0005(path)
    abans = path.read_bytes()
    with pytest.raises(RuntimeError, match="Migracions pendents"):
        initialize_database(create_engine(f"sqlite:///{path}"), "data")
    assert path.read_bytes() == abans


def test_una_bd_nova_neix_sense_el_motiu(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'nova.db'}")
    initialize_database(engine, "data")
    with engine.connect() as connection:
        assert "motiu" not in [r[1] for r in connection.exec_driver_sql("PRAGMA table_info(professors_baixa)")]
        assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar() == CURRENT_REVISION
    engine.dispose()


@pytest.mark.parametrize(
    "sql",
    [
        "ALTER TABLE professors_baixa ADD COLUMN inesperada TEXT",
        "CREATE INDEX inesperat ON professors_baixa (motiu)",
    ],
)
def test_una_forma_desconeguda_a_la_0005_es_rebutja_sense_tocar_res(tmp_path, sql):
    path = tmp_path / "desconeguda.db"
    bd_a_la_0005(path)
    with sqlite3.connect(path) as connection:
        connection.execute(sql)
    abans = path.read_bytes()
    copies = tmp_path / "copies"
    assert main(["--comprova", "--data", str(path)]) == 1
    assert main(["--aplica", "--data", str(path), "--backup-dir", str(copies)]) == 1
    assert path.read_bytes() == abans
    assert not copies.exists()
