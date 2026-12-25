"""Dependències de FastAPI: l'usuari que fa la petició i el rol que se li demana."""

import logging
from datetime import UTC

from fastapi import Depends, HTTPException, Request, status
from jwt import ExpiredSignatureError, PyJWTError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

import config.constants as constants
import i18n_setup
from auth import security
from auth.domain import Rol, UsuariActual, rol_de
from auth.repositories import UserRepository
from config import settings
from config.context import fixa_institucio_peticio
from configuracio.repositories import ConfiguracioRepository
from database import get_auth_db, get_data_db_session
from errors_domini import NoAutenticat, NoPermes
from horari.sincronitzacio import sincronitza_un_cop_al_dia
from prioritats.memoria import carrega_prioritats

log = logging.getLogger(__name__)

CENTRE_INEXISTENT = "El centre d'aquesta sessió ja no existeix: torna a entrar o canvia de centre"


def _prepara_institucio(institucio: str) -> str:
    """Deixa a punt la institució de la petició en curs: traduccions del seu
    idioma i prioritats (es carreguen un cop per institució i es recorden).
    Retorna l'idioma, que fixa get_current_user: s'executa en un fil i una
    ContextVar fixada aquí no arribaria a la ruta."""

    idioma = i18n_setup.IDIOMA_PER_DEFECTE
    try:
        with get_data_db_session(institucio, lectura=True) as db:
            idioma = ConfiguracioRepository.get(db, "idioma") or idioma
        i18n_setup.carrega_idioma(idioma)
    except Exception:
        log.warning("No s'ha pogut carregar l'idioma del centre", exc_info=True)
    if not constants.te_prioritats(institucio):
        # Sense prioritats el motor no troba candidats: si falla, que arribi
        with get_data_db_session(institucio, lectura=True) as db:
            carrega_prioritats(db)
    # Abans que la ruta obri la seva sessió de dades; una lectura d'horari
    # no ha d'obrir una sessió paral·lela que escrigui al mateix centre.

    sincronitza_un_cop_al_dia(institucio)
    return idioma


def nomes_des_de_la_mateixa_web(request: Request) -> None:
    """Dependència de tota l'app (main.py): la galeta SameSite=Lax també va amb
    un formulari o una petició d'una pàgina d'un altre subdomini del mateix
    domini. Les que canvien dades (tot el que no és GET, HEAD ni OPTIONS, també
    entrar) només s'accepten des de la mateixa web. El navegador diu d'on ve la
    petició (Sec-Fetch-Site); sense la capçalera (fora d'un navegador), no es
    pot saber i es deixa passar."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    if request.headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
        raise NoPermes("Petició d'un altre origen", codi="origen_no_permes")


def _creat_despres(user, ini: float) -> bool:
    # created_at és UTC sense fus (models.ara_utc); sense data (usuaris antics), no es pot saber
    return user.created_at is not None and user.created_at.replace(tzinfo=UTC).timestamp() > ini


def _valida_usuari(request: Request, db: Session, amb_centre: bool = True) -> UsuariActual:
    """L'usuari de la sessió. Amb `amb_centre`, també comprova que el centre
    de la sessió existeix i és actiu (per al superadmin, només que existeix)."""
    token = security.get_auth_token(request)
    if not token:
        raise NoAutenticat("No autenticat", codi="no_autenticat")
    try:
        payload = security.decode_access_token(token)
        username = payload.get("sub")
        institucio = payload.get("institucio")
        if not username:
            raise NoAutenticat("Token invàlid", codi="token_invalid")
    except ExpiredSignatureError as exc:
        # Sense activitat durant SESSIO_INACTIVITAT_MINUTS, o passat el màxim
        raise NoAutenticat("Sessió caducada", codi="sessio_caducada") from exc
    except PyJWTError as exc:
        raise NoAutenticat("Token invàlid", codi="token_invalid") from exc

    # Per l'id: si l'usuari s'esborra o es reanomena i un altre pren el seu nom,
    # la sessió no passa al nou. Tampoc si el nou rep el seu id (SQLite torna a
    # donar el més alt si s'esborra): el testimoni seria d'abans que existís.
    user = UserRepository.get_by_id(db, payload["uid"])
    rol = rol_de(user.role) if user else None
    if not user or not user.active or rol is None or _creat_despres(user, payload["ini"]):
        raise NoAutenticat("Usuari inactiu o inexistent", codi="usuari_inactiu")

    # Testimoni d'abans d'un canvi de contrasenya o d'un "tancar les altres sessions"
    if payload["sv"] != (user.versio_sessio or 0):
        raise NoAutenticat("Sessió tancada", codi="sessio_tancada")

    if user.role == Rol.SUPER_ADMIN:
        # Treballa amb la institució del testimoni (la que ha triat), no la seva
        institucio_activa = institucio or user.institucio
        if not institucio_activa:
            raise NoAutenticat("Token invàlid", codi="token_invalid")
    else:
        if not institucio or user.institucio != institucio:
            raise NoAutenticat("Token invàlid", codi="token_invalid")
        institucio_activa = user.institucio

    if amb_centre:
        # Esborrat des del servidor amb la sessió oberta: abans, 500 a tot
        if not settings.institucio_existeix(institucio_activa):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=CENTRE_INEXISTENT)
        # Com a l'entrada (auth.services.autentica): el superadmin hi treballa
        # encara que el centre estigui desactivat, i el pot tornar a activar
        if user.role != Rol.SUPER_ADMIN and not settings.is_institucio_activa(institucio_activa):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Institució inactiva")

    return UsuariActual(
        id=user.id,
        username=user.username,
        role=rol,
        institucio=institucio_activa,
        versio_sessio=user.versio_sessio or 0,
    )


async def get_current_user(request: Request, db: Session = Depends(get_auth_db)) -> UsuariActual:
    """Usuari autenticat de la petició. També fixa la institució de la petició
    (config.context), que és la que fa servir tot el codi que no rep la
    institució explícitament. Ha de ser async: una ContextVar fixada dins d'un
    fil (on FastAPI executa les dependències síncrones) no arribaria a la ruta."""
    user = await run_in_threadpool(_valida_usuari, request, db)
    fixa_institucio_peticio(user.institucio)
    idioma = await run_in_threadpool(_prepara_institucio, user.institucio)

    i18n_setup.setup_translation(idioma)
    return user


def get_current_user_without_centre(request: Request, db: Session = Depends(get_auth_db)) -> UsuariActual:
    """L'usuari de la sessió encara que el seu centre ja no existeixi o estigui
    desactivat: només per sortir-ne (canviar de centre). No fixa la institució
    de la petició: la ruta no ha de tocar les dades de cap centre."""
    return _valida_usuari(request, db, amb_centre=False)


def require_user(current_user: UsuariActual = Depends(get_current_user)) -> UsuariActual:
    return current_user


def require_admin(current_user: UsuariActual = Depends(get_current_user)) -> UsuariActual:
    if not current_user.es_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permisos insuficients")
    return current_user


def require_super_admin(current_user: UsuariActual = Depends(get_current_user)) -> UsuariActual:
    if not current_user.es_super_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permisos insuficients")
    return current_user


def require_super_admin_without_centre(
    current_user: UsuariActual = Depends(get_current_user_without_centre),
) -> UsuariActual:
    if not current_user.es_super_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permisos insuficients")
    return current_user
