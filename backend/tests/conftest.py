"""
Configuració comuna per als tests: posa el directori del backend al
sys.path i prepara variables d'entorn mínimes (SECRET_KEY, DATA_DIR cap a
un directori temporal) perquè els mòduls de l'app es puguin importar sense
dependre de la configuració real de desenvolupament ni tocar cap dada real.
"""

import atexit
import os
import shutil
import sys
import tempfile
import uuid
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("SECRET_KEY", "test-secret-key-nomes-per-als-tests")
os.environ.setdefault("ENVIRONMENT", "development")
# Els tests mai no han d'obrir un fitxer de registres configurat fora del test.
os.environ.pop("ACCESS_LOG_PATH", None)
# xdist executa cada worker en un procés: cadascun rep una carpeta, auth.db,
# variables d'entorn i globals de l'aplicació propis. El nom del worker al
# prefix fa visible l'aïllament si una prova falla.
worker = os.environ.get("PYTEST_XDIST_WORKER", "serie")
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix=f"gestor_tests_{worker}_data_")
# S'esborra en acabar: cada execució hi deixa centenars de centres de prova i,
# a /tmp (sovint en memòria), s'acabava omplint
atexit.register(shutil.rmtree, os.environ["DATA_DIR"], ignore_errors=True)
# Fixat explícitament: main.py fa load_dotenv(), que no sobreescriu variables
# ja definides. Així el .env de desenvolupament no pot redirigir els tests a
# l'auth.db de veritat.
os.environ["AUTH_DB_PATH"] = os.path.join(os.environ["DATA_DIR"], "auth.db")

import contextlib

import pytest


@pytest.fixture
def db_session():
    """Sessió de BD sobre una institució temporal i única per test, perquè
    els tests no comparteixin ni contaminin dades entre ells (ni toquin cap
    institució real)."""
    from database import get_data_db

    institucio = f"test_{uuid.uuid4().hex}"
    gen = get_data_db(institucio)
    session = next(gen)
    try:
        yield session
    finally:
        with contextlib.suppress(StopIteration):
            next(gen)


@pytest.fixture(autouse=True)
def _limit_de_peticions_net():
    """Els tests comparteixen IP: sense això, molts logins seguits dins d'un minut topen amb el límit."""
    from rate_limit import limiter

    limiter.reset()


@pytest.fixture(scope="session", autouse=True)
def _rellotge_de_la_suite():
    """Les fixtures de mòdul també emeten testimonis amb l'hora fixa."""
    from suport_rellotge import RellotgeDeProva

    import rellotge

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(rellotge, "_rellotge", RellotgeDeProva())
        yield


@pytest.fixture(autouse=True)
def rellotge_fix():
    """Cada test comença al mateix dia i hora, sense caducar per temps real."""
    from suport_rellotge import RellotgeDeProva

    import rellotge

    fix = RellotgeDeProva()
    # Un undo() del monkeypatch d’un test no ha de desfer el rellotge comú.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(rellotge, "_rellotge", fix)
        yield fix


@pytest.fixture
def config_auth_de_prova(monkeypatch):
    """Injecta tota la configuració validada al punt comú, per a tots els consumidors."""
    from config import auth

    def injecta(**variables):
        configuracio = auth.carrega_config_auth({**os.environ, **variables})
        monkeypatch.setattr(auth, "_config_auth", configuracio)
        return configuracio

    return injecta
