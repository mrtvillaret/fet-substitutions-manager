"""
Punt d'entrada del backend del Gestor de Substitucions: crea l'aplicació,
registra els gestors d'errors, els middlewares i tots els routers. Mapa del
codi: ARQUITECTURA.md.
"""

# Carregar variables d'entorn ABANS de qualsevol altre import
from dotenv import load_dotenv

load_dotenv()

import logging
import os
import time
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from jwt import PyJWTError
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

import rellotge
from absencia_coberta.router import router as absencia_coberta_router
from auth.dependencies import get_current_user, nomes_des_de_la_mateixa_web, require_admin
from auth.router import router as auth_router
from auth.security import decode_access_token, get_auth_token, registra_renovacio_sessio
from auth.services import crea_usuaris_inicials
from centres.router import router as centres_router
from config.access_log import configure_access_logger, request_route
from config.auth import get_config_auth
from configuracio.router import router as configuracio_router
from configuracio_examens.router import router as config_examens_router
from cursos.router import router as cursos_router
from dades.router import router as dades_router
from database import create_auth_tables, get_auth_db_session, get_engine_for_institucio
from errors_domini import MissingXmlError
from errors_servidor import registra_gestors_errors
from estadistiques.router import router as estadistiques_router
from grups.router import router as grups_router
from grups.router import router_admin as grups_admin_router
from horari.router import router as horari_router
from horari.router import router_admin as horari_admin_router
from ordre_guardies.router import router as ordre_guardies_router
from pdf import informes as informes_pdf
from pdf.router import router as pdf_router
from planificador.router import router as planificador_router
from prioritats.router import router as prioritats_router
from rate_limit import limit_superat, limiter
from substitucions.router import router as substitucions_router
from usuaris.router import router as usuaris_router
from vigilancies.router import router as vigilancies_router
from vigilancies.router import router_admin as vigilancies_admin_router

log = logging.getLogger(__name__)
access_logger = logging.getLogger("uvicorn.error")


def _prepara_centre_per_defecte():
    """La carpeta i el gestor.db del centre per defecte del servidor
    (APP_INSTITUCIO, o «exemple»), si encara no hi són (README).

    Les prioritats no es carreguen aquí: cada petició les carrega per al seu
    centre (auth.dependencies). Abans es carregaven en arrencar, però sense
    cap petició en curs quedaven desades sota el centre None i no les llegia
    ningú."""
    institucio = os.getenv("APP_INSTITUCIO") or "exemple"
    try:
        get_engine_for_institucio(institucio)
    except Exception:
        log.warning("No s'ha pogut preparar la BD del centre per defecte", exc_info=True)


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001 (la signatura que demana FastAPI)
    """Inicialitza els recursos persistents només quan arrenca el servidor."""

    global access_logger
    access_logger = configure_access_logger()
    create_auth_tables()
    with get_auth_db_session() as db:
        crea_usuaris_inicials(db)
    _prepara_centre_per_defecte()
    yield


# Fora de desenvolupament no es publica ni la documentació interactiva ni
# l'esquema OpenAPI: donen el mapa complet de l'API a qui no ha entrat.
app = FastAPI(
    lifespan=lifespan,
    title="Gestor Substitucions API",
    description="API REST per gestionar substitucions i vigilàncies",
    version="1.0.0",
    docs_url="/docs" if get_config_auth().is_development else None,
    redoc_url="/redoc" if get_config_auth().is_development else None,
    openapi_url="/openapi.json" if get_config_auth().is_development else None,
    # Les peticions que canvien dades, només des de la mateixa web (totes les rutes)
    dependencies=[Depends(nomes_des_de_la_mateixa_web)],
)


# Errors del domini → 4xx; errors interns → només una referència (errors_servidor.py)
registra_gestors_errors(app)


@app.exception_handler(MissingXmlError)
async def missing_xml_exception_handler(request: Request, exc: MissingXmlError):  # noqa: ARG001 (signatura de FastAPI)
    return JSONResponse(
        status_code=400,
        content={
            "detail": str(exc),
            "codi": exc.codi,
            "params": exc.params,
            "xml_missing": True,
            "institucio": exc.institucio,
        },
    )


registra_renovacio_sessio(app)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        duration_ms = int((time.perf_counter() - start) * 1000)
        _log_request(request, duration_ms, 500)
        raise
    duration_ms = int((time.perf_counter() - start) * 1000)
    _log_request(request, duration_ms, response.status_code)
    return response


def _sense_control(text: str) -> str:
    return "".join(c if c.isprintable() else repr(c)[1:-1] for c in text)


def _log_request(request: Request, duration_ms: int, status_code: int) -> None:
    username = "-"
    role = "-"
    instit = "-"
    token = get_auth_token(request)
    if token:
        try:
            payload = decode_access_token(token)
            username = payload.get("sub") or "-"
            role = payload.get("role") or "-"
            instit = payload.get("institucio") or "-"
        except PyJWTError:
            pass

    # Un salt de línia (o un altre caràcter de control) al nom faria línies falses
    username, role, instit = (_sense_control(str(valor)) for valor in (username, role, instit))
    path = request_route(request)
    timestamp = rellotge.ara().strftime("%Y-%m-%d %H:%M:%S")
    access_logger.info(
        f"{timestamp} | {username} ({role}@{instit}) | {request.method} {path} | {status_code} | {duration_ms}ms"
    )


app.state.limiter = limiter
# Starlette tipa els gestors amb Exception; aquest només rep RateLimitExceeded
app.add_exception_handler(RateLimitExceeded, limit_superat)  # type: ignore[arg-type]
app.add_middleware(SlowAPIMiddleware)

# ===== Registre de routers modularitzats =====
app.include_router(auth_router)
app.include_router(config_examens_router, dependencies=[Depends(require_admin)])
app.include_router(grups_router, dependencies=[Depends(get_current_user)])
app.include_router(grups_admin_router, dependencies=[Depends(require_admin)])
app.include_router(pdf_router, dependencies=[Depends(get_current_user)])
app.include_router(vigilancies_router, dependencies=[Depends(get_current_user)])
app.include_router(vigilancies_admin_router, dependencies=[Depends(require_admin)])
app.include_router(substitucions_router, dependencies=[Depends(get_current_user)])
app.include_router(ordre_guardies_router, dependencies=[Depends(get_current_user)])
app.include_router(configuracio_router, dependencies=[Depends(require_admin)])
app.include_router(centres_router, dependencies=[Depends(require_admin)])
app.include_router(horari_admin_router, dependencies=[Depends(require_admin)])
app.include_router(estadistiques_router, dependencies=[Depends(require_admin)])
app.include_router(prioritats_router, dependencies=[Depends(require_admin)])
app.include_router(absencia_coberta_router, dependencies=[Depends(require_admin)])
app.include_router(horari_router, dependencies=[Depends(get_current_user)])
app.include_router(usuaris_router, dependencies=[Depends(get_current_user)])
app.include_router(planificador_router, dependencies=[Depends(require_admin)])
app.include_router(informes_pdf.router, dependencies=[Depends(require_admin)])
app.include_router(cursos_router, dependencies=[Depends(get_current_user)])
app.include_router(dades_router, dependencies=[Depends(require_admin)])


# ===== Endpoints generals (no modularitzats) =====


@app.get("/")
async def root():
    """Health check"""
    return {"status": "ok", "message": "Gestor Substitucions API", "docs": "/docs"}


@app.get("/api/health")
async def health():
    """Health check per l'API"""
    return {"status": "ok"}


# ===== Punt d'entrada per executar amb uvicorn =====
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000, reload=True)  # només aquest ordinador
