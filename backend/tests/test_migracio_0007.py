"""Migració 0007: fora la clau logo_path de la configuració (BD inventades).

Només s'esborra aquesta fila; l'esquema i la resta de la BD no canvien, i la
configuració continua donant el logo calculat (cami_logo)."""

import sqlite3

import pytest
from alembic import command
from sqlalchemy import create_engine
from suport_schema_history import preserved_rows

from schema_migrations.runner import alembic_config, database_state, initialize_database
from schema_migrations.schema import (
    BASE_REVISION,
    CURRENT_REVISION,
    SENSE_MOTIU_REVISION,
    create_base,
    current_signature,
    schema_signature,
)
from scripts.migra_esquemes import main

CONFIGURACIO = [("logo_path", "/una/ruta/inventada/logo.png"), ("idioma", "ca"), ("prova", "conserva")]


def bd_a_la_0006(path):
    """Esquema de la 0006 estampat, amb una configuració inventada que porta logo_path."""
    engine = create_engine(f"sqlite:///{path}")
    with engine.connect() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        create_base(connection, "data")
        config = alembic_config(connection, "data")
        command.stamp(config, BASE_REVISION)
        command.upgrade(config, SENSE_MOTIU_REVISION)
        connection.exec_driver_sql("INSERT INTO configuracio (clau, valor) VALUES (?, ?)", CONFIGURACIO)
        connection.commit()
    engine.dispose()


def test_la_0007_esborra_logo_path_i_conserva_la_resta(tmp_path):
    path = tmp_path / "centre.db"
    bd_a_la_0006(path)
    abans = preserved_rows(path)
    copies = tmp_path / "copies"
    assert main(["--aplica", "--data", str(path), "--backup-dir", str(copies)]) == 0
    assert preserved_rows(next(copies.glob("*.db"))) == abans
    despres = preserved_rows(path)
    assert {k: v for k, v in despres.items() if k != "configuracio"} == {
        k: v for k, v in abans.items() if k != "configuracio"
    }
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT clau, valor FROM configuracio ORDER BY clau").fetchall() == [
            ("idioma", "ca"),
            ("prova", "conserva"),
        ]
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == CURRENT_REVISION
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


def test_el_backend_no_arrenca_amb_la_0007_pendent(tmp_path):
    path = tmp_path / "centre.db"
    bd_a_la_0006(path)
    abans = path.read_bytes()
    with pytest.raises(RuntimeError, match="Migracions pendents"):
        initialize_database(create_engine(f"sqlite:///{path}"), "data")
    assert path.read_bytes() == abans
