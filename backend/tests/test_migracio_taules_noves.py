"""Migracions 0008 i 0009: taules noves i buides (BD inventades).

La 0008 crea les de l'«Ordre de guàrdies» i la 0009, la dels candidats de la
quota. L'esquema i les files de la resta de la BD no canvien, i a l'auth.db no
hi ha res."""

import sqlite3

import pytest
from alembic import command
from sqlalchemy import create_engine
from suport_schema_history import preserved_rows

from schema_migrations.runner import alembic_config, database_state, initialize_database
from schema_migrations.schema import (
    BASE_REVISION,
    CURRENT_REVISION,
    LOGO_REVISION,
    ORDRE_GUARDIES_REVISION,
    ORDRE_GUARDIES_TABLES,
    QUOTA_TABLES,
    create_base,
    current_signature,
    schema_signature,
)
from scripts.migra_esquemes import main

# Des d'on es migra i quines taules hi han de sortir buides
DES_DE = pytest.mark.parametrize(
    ("revisio", "taules"),
    [(LOGO_REVISION, ORDRE_GUARDIES_TABLES + QUOTA_TABLES), (ORDRE_GUARDIES_REVISION, QUOTA_TABLES)],
    ids=["0007", "0008"],
)


def bd_a(path, revisio, kind="data"):
    """Esquema de la `revisio` estampat, amb una fila inventada."""
    engine = create_engine(f"sqlite:///{path}")
    with engine.connect() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        create_base(connection, kind)
        config = alembic_config(connection, kind)
        command.stamp(config, BASE_REVISION)
        command.upgrade(config, revisio)
        if kind == "auth":
            connection.exec_driver_sql(
                "INSERT INTO users (username, password_hash, institucio) VALUES ('prova', 'hash', 'centre_prova')"
            )
        else:
            connection.exec_driver_sql("INSERT INTO configuracio (clau, valor) VALUES ('prova', 'conserva')")
        connection.commit()
    engine.dispose()


@DES_DE
@pytest.mark.parametrize("kind", ["data", "auth"])
def test_crea_les_taules_buides_i_conserva_la_resta(tmp_path, kind, revisio, taules):
    path = tmp_path / "centre.db"
    bd_a(path, revisio, kind)
    abans = preserved_rows(path)
    copies = tmp_path / "copies"
    assert main(["--aplica", f"--{kind}", str(path), "--backup-dir", str(copies)]) == 0
    assert preserved_rows(path) == abans
    with sqlite3.connect(path) as connection:
        existents = {nom for (nom,) in connection.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
        assert (set(taules) <= existents) == (kind == "data")
        if kind == "data":
            assert all(connection.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] == 0 for t in taules)
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == CURRENT_REVISION
    engine = create_engine(f"sqlite:///{path}")
    with engine.connect() as connection:
        assert schema_signature(connection) == current_signature(kind)
        assert database_state(connection, kind) == "vigent"
    engine.dispose()
    # Idempotent: tornar-la a aplicar no toca ni un byte ni fa cap còpia nova.
    migrada = path.read_bytes()
    assert main(["--aplica", f"--{kind}", str(path), "--backup-dir", str(copies)]) == 0
    initialize_database(create_engine(f"sqlite:///{path}"), kind)
    assert path.read_bytes() == migrada
    assert len(list(copies.glob("*.db"))) == 1


@DES_DE
def test_el_backend_no_arrenca_amb_migracions_pendents(tmp_path, revisio, taules):
    path = tmp_path / "centre.db"
    bd_a(path, revisio)
    abans = path.read_bytes()
    with pytest.raises(RuntimeError, match="Migracions pendents"):
        initialize_database(create_engine(f"sqlite:///{path}"), "data")
    assert path.read_bytes() == abans
