"""
Configuració de bases de dades SQLite amb SQLAlchemy
- auth.db global per usuaris
- gestor.db per institució
"""

import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from schema_migrations.runner import initialize_database

BASE_DIR = Path(__file__).resolve().parent
# Per defecte (sense DATA_DIR), la carpeta data/ de l'arrel del projecte, al
# costat de backend/. Una subcarpeta per centre: data/centre1, data/centre2, etc.
PROJECT_DATA_ROOT = BASE_DIR.parent / "data"
DATA_BASE_DIR = Path(os.getenv("DATA_DIR", PROJECT_DATA_ROOT))


def _create_engine(db_path: Path):
    engine = create_engine(
        f"sqlite:///{db_path}", connect_args={"check_same_thread": False}, poolclass=NullPool, echo=False
    )

    @event.listens_for(engine, "connect")
    def _activa_foreign_keys(dbapi_connection, connection_record):
        # SQLite ignora els ON DELETE CASCADE de l'esquema si no s'activa
        # explícitament per connexió; sense això els esborrats en cascada
        # (p.ex. nivell -> grups/assignatures) no fan res.
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.close()

    @event.listens_for(engine, "begin")
    def _comenca_transaccio(connection):
        opcions = connection.get_execution_options()
        if opcions.get("sqlite_nomes_lectura", False):
            # Només per a aquesta connexió (NullPool la tanca en acabar): SQLite
            # rebutja qualsevol escriptura, no cal confiar que el codi no n'intenti.
            connection.exec_driver_sql("PRAGMA query_only=ON")
        elif not opcions.get("sqlite_lectura", False) and not opcions.get("sqlite_manual_begin", False):
            connection.exec_driver_sql("BEGIN IMMEDIATE")

    return engine


def inicia_escriptura(db: Session) -> None:
    """Rellegir les regles dins d'una transacció d'escriptura, també a auth.

    Auth havia llegit l'usuari per autenticar-lo. Allibera aquella lectura
    abans de reservar l'escriptura; mai descarta mutacions pendents.
    """
    bind = db.get_bind()
    if bind.get_execution_options().get("sqlite_nomes_lectura", False):
        raise RuntimeError("Una sessió de només lectura no pot passar a escriptura")
    if bind.get_execution_options().get("sqlite_lectura", False):
        if db.new or db.dirty or db.deleted:
            raise RuntimeError("No es pot canviar una sessió amb canvis pendents a escriptura")
        db.rollback()
        db.bind = bind.execution_options(sqlite_lectura=False)
    db.connection()  # l'esdeveniment begin obté el bloqueig abans de validar


def get_auth_db_path() -> Path:
    # auth.db està a l'arrel de data/ (global per totes les institucions)
    return Path(os.getenv("AUTH_DB_PATH", DATA_BASE_DIR / "auth.db"))


AUTH_ENGINE = _create_engine(get_auth_db_path())
AuthSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=AUTH_ENGINE)


def create_auth_tables():
    """Inicialitza o comprova la versió de l’esquema global."""
    initialize_database(AUTH_ENGINE, "auth")


def get_data_dir_for_institucio(institucio: str) -> Path:
    # Comença per lletra o xifra, sense ".."; i el camí ha de quedar dins de la carpeta de dades
    base = os.path.abspath(DATA_BASE_DIR)
    cami = os.path.normpath(os.path.join(base, institucio))
    if not re.fullmatch(r"(?!.*\.\.)[a-z0-9][a-z0-9_.-]*", institucio) or not cami.startswith(base + os.sep):
        raise ValueError("Institucio invalida")
    return Path(cami)


def create_data_tables(engine):
    """Inicialitza o comprova la versió de les dades d’un centre."""
    initialize_database(engine, "data")


@lru_cache(maxsize=None)
def get_engine_for_institucio(institucio: str):
    data_dir = get_data_dir_for_institucio(institucio)
    data_dir.mkdir(parents=True, exist_ok=True)
    db_path = data_dir / "gestor.db"
    engine = _create_engine(db_path)
    create_data_tables(engine)
    return engine


def get_auth_db() -> Iterator[Session]:
    # Autenticar només llegeix. Els serveis que muten auth criden
    # inicia_escriptura abans de tornar a llegir usuaris i regles.
    db = AuthSessionLocal(bind=AUTH_ENGINE.execution_options(sqlite_lectura=True))
    try:
        yield db
    finally:
        db.close()


def _opcions_de_sessio(lectura: bool, nomes_lectura: bool) -> dict:
    """`lectura`: sense reservar l'escriptura (es pot passar a escriptura amb
    inicia_escriptura). `nomes_lectura`: a més, SQLite rebutja qualsevol
    escriptura i la sessió no pot passar a escriptura."""
    if nomes_lectura:
        return {"sqlite_lectura": True, "sqlite_nomes_lectura": True}
    return {"sqlite_lectura": lectura}


def get_data_db(institucio: str, *, lectura: bool = False, nomes_lectura: bool = False):
    engine = get_engine_for_institucio(institucio).execution_options(**_opcions_de_sessio(lectura, nomes_lectura))
    db = Session(bind=engine, autoflush=False, info={"institucio": institucio})
    try:
        yield db
    finally:
        db.close()


@contextmanager
def get_auth_db_session():
    db = AuthSessionLocal()
    try:
        yield db
    finally:
        db.close()


# La mateixa sessió fora de les rutes: `with get_data_db_session(institucio) as db:`.
get_data_db_session = contextmanager(get_data_db)
