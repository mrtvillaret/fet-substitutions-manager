"""
Com responen els errors.

- Errors del domini (errors_domini.py): cada categoria té el seu status
  (STATUS_PER_CATEGORIA) i la resposta és la d'una HTTPException amb el codi
  estable i els paràmetres de l'error: {"detail": "<missatge>", "codi":
  "contrasenya_curta", "params": {"minim": 8}}. El `detail` es manté (és el
  que llegeixen els clients que no coneixen el codi); la web tradueix el
  missatge a partir del codi quan en té la traducció (`errors.<codi>`).
  També NoAutenticat (401): la web en mira el codi per saber si la sessió
  s'ha tancat (`sessio_tancada`) o ha caducat.
- Errors interns (5xx): el detall es desa al registre del servidor i l'usuari
  només rep una referència curta. Moltes rutes responen
  `HTTPException(500, detail=f"...{str(e)}")`, i aquest detall pot contenir
  informació interna (consultes SQL, rutes de fitxers...). En lloc de
  canviar-les una per una, aquest gestor intercepta qualsevol resposta 5xx:
  registra el detall amb una referència i respon només {"error_ref":
  "a1b2c3d4"}, que la web mostra amb el seu missatge traduït d'"Error intern
  del servidor".
- Els 422 de validació de l'entrada no tornen el valor rebut (pot ser una contrasenya).
- Els altres 4xx (HTTPException amb un missatge per a l'usuari) no es toquen.
"""

import logging
import uuid

from fastapi import Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from config.access_log import request_route
from errors_domini import Conflicte, ErrorDeDomini, NoAutenticat, NoPermes, NoTrobat, NoValid

logger = logging.getLogger("uvicorn.error")


def registra_excepcio(missatge: str) -> str:
    """Desa al registre l'excepció que s'està tractant (amb la traça) i una
    referència curta, i retorna la referència: per als errors interns que no
    aturen l'operació (la resposta en dona un missatge genèric amb la
    referència). Es crida des d'un `except`."""
    ref = uuid.uuid4().hex[:8]
    logger.exception("%s [ref %s]", missatge, ref)
    return ref


def _resposta_error_intern(status_code: int, request: Request, detall) -> JSONResponse:
    ref = uuid.uuid4().hex[:8]
    logger.error("Error %s [ref %s] %s %s: %s", status_code, ref, request.method, request_route(request), detall)
    return JSONResponse(status_code=status_code, content={"error_ref": ref})


async def _gestor_http(request: Request, exc: StarletteHTTPException):
    if exc.status_code >= 500:
        return _resposta_error_intern(exc.status_code, request, exc.detail)
    return await http_exception_handler(request, exc)


STATUS_PER_CATEGORIA: dict[type, int] = {NoAutenticat: 401, NoTrobat: 404, NoPermes: 403, NoValid: 400, Conflicte: 409}


async def _gestor_error_de_domini(request: Request, exc: ErrorDeDomini):
    # Una subclasse (p. ex. ContrasenyaCurta(NoValid)) fa servir el status de la seva categoria
    status = next((STATUS_PER_CATEGORIA[c] for c in type(exc).__mro__ if c in STATUS_PER_CATEGORIA), None)
    if status is None:  # una categoria nova sense status: és un error del codi
        return _resposta_error_intern(500, request, f"{type(exc).__name__} sense status: {exc.missatge}")
    return JSONResponse(status_code=status, content={"detail": exc.missatge, "codi": exc.codi, "params": exc.params})


async def _gestor_validacio(request: Request, exc: RequestValidationError):  # noqa: ARG001 (signatura de FastAPI)
    # El de FastAPI hi posa el valor rebut («input»): el d'un login incomplet
    # hi portaria la contrasenya. Només on, què i el missatge.
    errors = [{"type": e["type"], "loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})


async def _gestor_no_controlat(request: Request, exc: Exception):
    logger.exception("Excepció no controlada a %s %s", request.method, request_route(request))
    return _resposta_error_intern(500, request, f"{type(exc).__name__}: {exc}")


def registra_gestors_errors(app) -> None:
    """Els gestors d'errors de l'aplicació: main.py i les apps dels tests."""
    app.add_exception_handler(ErrorDeDomini, _gestor_error_de_domini)
    app.add_exception_handler(RequestValidationError, _gestor_validacio)
    app.add_exception_handler(StarletteHTTPException, _gestor_http)
    app.add_exception_handler(Exception, _gestor_no_controlat)
