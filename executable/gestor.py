"""El gestor sencer en un sol ordinador: el backend i les pantalles, al navegador.

Ho empaqueta PyInstaller (gestor.spec). Les dades i la clau són a la carpeta de
l'usuari (o a DATA_DIR). No demana contrasenya: el programa mateix obre la sessió
de qui l'engega, amb un enllaç que caduca; ningú més no hi pot entrar.
"""

import asyncio
import contextlib
import ctypes
import io
import mimetypes
import os
import secrets
import socket
import sys
import time
import traceback
import webbrowser
from http.client import HTTPException
from pathlib import Path
from urllib.error import URLError
from urllib.parse import parse_qs
from urllib.request import ProxyHandler, build_opener

import jwt
from dotenv import load_dotenv

PORT = 8570
RECURSOS = Path(__file__).resolve().parent
MINUTS_DE_L_ENLLAC = 5
DIES_DE_SESSIO = 365
SEGONS_SENSE_PESTANYES = 10  # el marge per recarregar la pàgina o tornar a obrir el programa


def carpeta_de_dades() -> Path:
    if fixada := os.getenv("DATA_DIR"):
        return Path(fixada).resolve()
    if sys.platform == "win32":
        return Path(os.environ["LOCALAPPDATA"]) / "GestorSubstitucions" / "dades"
    return Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "gestor-substitucions"


def prepara_entorn(dades: Path) -> None:
    """Les variables del README. Les secretes, en un fitxer que el primer cop s'escriu sol."""
    dades.mkdir(parents=True, exist_ok=True)
    secretes = dades / "gestor.env"
    if not secretes.exists():
        with open(os.open(secretes, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as fitxer:
            fitxer.write(f"SECRET_KEY={secrets.token_hex(32)}\nADMIN_PASSWORD={secrets.token_hex(16)}\n")
    load_dotenv(secretes, override=True)
    os.environ.update(
        DATA_DIR=str(dades),
        AUTH_DB_PATH=str(dades / "auth.db"),
        ACCESS_LOG_PATH=str(dades / "accessos.log"),
        ADMIN_USERNAME="gestor",
        ADMIN_INSTITUCIO="centre",
        APP_INSTITUCIO="centre",
        COOKIE_SECURE="false",
        COOKIE_NAME="gestor_local",
        SESSIO_INACTIVITAT_MINUTS=str(DIES_DE_SESSIO * 24 * 60),
        SESSIO_MAXIMA_HORES=str(DIES_DE_SESSIO * 24),
        PYTHON_DOTENV_DISABLED="1",  # cap altre .env que hi hagi pel camí
    )


def actualitza_dades(dades: Path) -> None:
    """Si les dades són d'una versió anterior del programa, les adapta; abans en fa una còpia, i es
    guarda només la darrera. Si falla, les dades es queden com eren."""
    from scripts.migra_esquemes import run  # noqa: PLC0415

    copies = dades / "copia-abans-d-actualitzar"
    velles = list(copies.glob("*.db"))
    bases = [("auth", f) for f in [dades / "auth.db"] if f.exists()] + [("data", f) for f in dades.glob("*/gestor.db")]
    with contextlib.redirect_stdout(io.StringIO()):
        run(bases, apply=True, backup_dir=copies)
    if len(list(copies.glob("*.db"))) > len(velles):
        for vella in velles:
            vella.unlink()


def clau_de_l_enllac() -> str:
    # Diferent de la de les sessions: un enllaç no val com a testimoni, ni al revés
    return os.environ["SECRET_KEY"] + "-enllac"


def enllac(url: str) -> str:
    caduca = int(time.time()) + MINUTS_DE_L_ENLLAC * 60
    return f"{url}/entra?clau={jwt.encode({'exp': caduca}, clau_de_l_enllac(), algorithm='HS256')}"


def aplicacio(atura):
    """/api, el backend; la resta, les pantalles. Com el Caddy i l'nginx del servidor.
    `atura()`: quan es tanca l'última pestanya o s'hi tria «Tanca el programa»."""
    from auth.repositories import UserRepository  # noqa: PLC0415 — llegeixen l'entorn en importar-se
    from auth.security import set_auth_cookie, testimoni_de_sessio  # noqa: PLC0415
    from database import get_auth_db_session  # noqa: PLC0415
    from main import app as backend  # noqa: PLC0415
    from starlette.middleware.trustedhost import TrustedHostMiddleware  # noqa: PLC0415
    from starlette.responses import RedirectResponse  # noqa: PLC0415
    from starlette.staticfiles import StaticFiles  # noqa: PLC0415

    # A Windows el tipus surt del registre, i pot dir que un .js és text
    mimetypes.add_type("text/javascript", ".js")

    class Pantalles(StaticFiles):
        def lookup_path(self, path):
            cami, estat = super().lookup_path(path)
            return (cami, estat) if estat else super().lookup_path("index.html")

        def file_response(self, *args, **kwargs):
            resposta = super().file_response(*args, **kwargs)
            resposta.headers["Cache-Control"] = "no-cache"
            return resposta

    def entra(consulta: bytes) -> RedirectResponse:
        resposta = RedirectResponse("/", status_code=303)
        try:
            jwt.decode(parse_qs(consulta.decode()).get("clau", [""])[0], clau_de_l_enllac(), algorithms=["HS256"])
        except jwt.PyJWTError:
            return resposta  # caducat (p. ex. de l'historial): si no hi ha sessió, la pantalla d'entrada
        with get_auth_db_session() as db:
            usuari = UserRepository.get_by_username(db, os.environ["ADMIN_USERNAME"])
            if usuari and usuari.active:
                set_auth_cookie(resposta, testimoni_de_sessio(usuari))
        return resposta

    pantalles = Pantalles(directory=RECURSOS / "web", html=True)

    pestanyes = 0
    darrera_peticio = 0.0

    async def pestanya(scope, receive, send):
        """Cada pàgina oberta hi està connectada (frontend/src/programaLocal.js). Només
        compta el comiat: una connexió tallada pot ser una pestanya adormida."""
        nonlocal pestanyes, darrera_peticio
        capcaleres = dict(scope["headers"])
        await receive()
        if capcaleres.get(b"origin") != b"http://" + capcaleres[b"host"]:
            await send({"type": "websocket.close"})  # una altra web
            return
        await send({"type": "websocket.accept"})
        pestanyes += 1
        missatge = None
        while (rebut := await receive())["type"] == "websocket.receive":
            missatge = rebut.get("text")
            if missatge == "atura":
                atura()
        pestanyes -= 1
        darrera_peticio = time.monotonic()
        if missatge == "adeu":
            while not pestanyes:
                if time.monotonic() - darrera_peticio > SEGONS_SENSE_PESTANYES:
                    atura()
                    return
                await asyncio.sleep(1)

    async def tria(scope, receive, send):
        nonlocal darrera_peticio
        darrera_peticio = time.monotonic()
        if scope["type"] == "websocket" and scope["path"] == "/pestanya":
            await pestanya(scope, receive, send)
        elif scope["type"] != "http" or scope["path"].startswith("/api/"):
            await backend(scope, receive, send)
        elif scope["path"] == "/entra":
            await entra(scope["query_string"])(scope, receive, send)
        else:
            await pantalles(scope, receive, send)

    # Cap altra web no hi pot arribar fent passar el seu nom per aquest ordinador
    return TrustedHostMiddleware(tria, allowed_hosts=["127.0.0.1"])


def ja_en_marxa(url: str) -> bool:
    try:
        # Sense el proxy del centre: és aquest mateix ordinador
        with build_opener(ProxyHandler({})).open(f"{url}/api/health", timeout=2) as resposta:
            return resposta.read() == b'{"status":"ok"}'
    except (URLError, OSError, HTTPException):
        return False


def obre_navegador(url: str) -> None:
    # PyInstaller hi posa les seves llibreries; el navegador ha de fer servir les del sistema
    original = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
    if original is None:
        os.environ.pop("LD_LIBRARY_PATH", None)
    else:
        os.environ["LD_LIBRARY_PATH"] = original
    webbrowser.open(url)


def engega() -> None:
    import uvicorn  # noqa: PLC0415

    port = int(os.getenv("GESTOR_PORT", PORT))
    url = f"http://127.0.0.1:{port}"
    if sys.stdout:
        sys.stdout.reconfigure(errors="replace")  # la carpeta de l'usuari pot tenir qualsevol lletra
    dades = carpeta_de_dades()
    prepara_entorn(dades)
    if ja_en_marxa(url):
        obre_navegador(enllac(url))
        return
    servidor = None

    def atura() -> None:
        servidor.should_exit = True

    try:
        escolta = socket.create_server(("127.0.0.1", port))
    except OSError as error:
        for _ in range(10):  # potser encara s'engega: l'han obert dues vegades seguides
            if ja_en_marxa(url):
                obre_navegador(enllac(url))
                return
            time.sleep(1)
        raise SystemExit(
            f"  Un altre programa fa servir el port {port}. Tanqueu-lo i torneu-ho a provar.\n"
            f"  Another program is using port {port}. Close it and try again."
        ) from error
    if sys.stdout is None:  # a Windows, sense terminal: el que hi sortiria, en un fitxer
        sys.stdout = sys.stderr = (dades / "gestor.log").open("w", encoding="utf-8", buffering=1)
    if sys.platform == "win32":
        ctypes.windll.kernel32.CreateMutexW(None, False, "GestorSubstitucions")  # l'AppMutex de windows.iss
    with escolta:
        try:
            actualitza_dades(dades)
        except Exception as error:
            raise SystemExit(
                f"  No es poden obrir les dades; no s'hi ha canviat res: {dades}\n"
                "  Potser són d'una versió més nova: instal·leu l'última versió del programa.\n\n"
                f"  The data can't be opened; nothing has been changed: {dades}\n"
                "  It may come from a newer version: install the latest version of the program.\n\n"
                f"  ({type(error).__name__}: {error})"
            ) from error
        servidor = uvicorn.Server(uvicorn.Config(aplicacio(atura), log_level="warning", proxy_headers=False))
        print(
            "\n  Gestor de Substitucions / Substitution Manager\n\n"
            f"  Dades / Data: {dades}\n\n"
            "  S'obre al navegador. El primer cop, pugeu-hi l'horari de FET.\n"
            "  Deixeu el terminal obert: el programa s'atura sol quan el tanqueu al navegador.\n"
            "  Si us demana usuari, torneu a obrir el programa.\n\n"
            "  It opens in your browser. The first time, upload your FET timetable.\n"
            "  Keep the terminal open: the program stops by itself when you close it in the browser.\n"
            "  If it asks for a user name, open the program again.\n",
            flush=True,
        )
        obre_navegador(enllac(url))
        servidor.run(sockets=[escolta])


def main() -> None:
    try:
        engega()
    except (Exception, SystemExit) as error:
        text = str(error) if isinstance(error, SystemExit) else traceback.format_exc()
        if sys.__stdout__:
            print(text, flush=True)
        else:  # a Windows no hi ha terminal
            ctypes.windll.user32.MessageBoxW(None, text, "Gestor de Substitucions", 0x10)  # icona d'error
        sys.exit(1)


if __name__ == "__main__":
    main()
