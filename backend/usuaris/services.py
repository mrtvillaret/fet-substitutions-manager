"""Regles de la gestió d'usuaris: qui pot veure, crear, editar, desactivar i
esborrar quins usuaris."""

from sqlalchemy.orm import Session

from auth.domain import Rol, UsuariActual
from auth.repositories import UserRepository
from auth.security import hash_password
from auth.services import comprova_no_protegit, valida_contrasenya
from config import settings
from configuracio.repositories import ConfiguracioRepository
from database import get_data_db_session, inicia_escriptura
from errors_domini import Conflicte, NoPermes, NoTrobat, NoValid
from models import User


def _noms_visibles(institucions) -> dict[str, str]:
    noms = {}
    for institucio in institucions:
        with get_data_db_session(institucio, lectura=True) as data_db:
            noms[institucio] = ConfiguracioRepository.nom_visible_institucio(data_db, institucio)
    return noms


def fitxa(user: User, nom_visible: str | None = None) -> dict:
    """L'usuari tal com el veu la pantalla d'usuaris."""
    if nom_visible is None:
        nom_visible = _noms_visibles([user.institucio])[user.institucio]
    return {
        "id": user.id,
        "username": user.username,
        "institucio": user.institucio,
        "institucio_display_name": nom_visible,
        "role": user.role,
        "active": user.active,
    }


def llista_usuaris(db: Session, current_user: UsuariActual) -> list[dict]:
    """El superadmin els veu tots; l'admin, els del seu centre menys el superadmin."""
    if current_user.es_super_admin:
        users = UserRepository.list_all(db)
    else:
        users = [u for u in UserRepository.list_by_institucio(db, current_user.institucio) if u.role != Rol.SUPER_ADMIN]
    noms = _noms_visibles({u.institucio for u in users})
    return [fitxa(u, noms.get(u.institucio, u.institucio)) for u in users]


def _comprova_rol(role: str) -> None:
    if role not in tuple(Rol):
        raise NoValid("Rol invàlid", codi="rol_invalid")


def _comprova_institucio_existeix(institucio: str) -> None:
    if institucio not in settings.get_institucions_disponibles():
        raise NoValid("Institució inexistent", codi="institucio_inexistent")


def _usuari_a_gestionar(db: Session, user_id: int, current_user: UsuariActual) -> User:
    """Un admin només gestiona els usuaris que veu a la llista (els del seu centre,
    menys el superadmin). Els altres, com si no hi fossin: el mateix 404, perquè
    no pugui saber quins ids hi ha als altres centres."""
    user = UserRepository.get_by_id(db, user_id)
    if not user or not (
        current_user.es_super_admin or (user.institucio == current_user.institucio and user.role != Rol.SUPER_ADMIN)
    ):
        raise NoTrobat("Usuari no trobat", codi="usuari_no_trobat")
    return user


def _comprova_nom_lliure(db: Session, username: str, excepte: User | None = None) -> None:
    altre = UserRepository.get_by_username(db, username)
    if altre and altre is not excepte:
        raise Conflicte("Ja existeix un usuari amb aquest nom", codi="nom_d_usuari_repetit")


def _comprova_que_no_es_treu_a_si_mateix(user: User, current_user: UsuariActual, accio: str) -> None:
    """Ningú no es pot desactivar ni esborrar a si mateix: es quedaria fora."""
    if user.id == current_user.id and accio == "desactivar":
        raise NoPermes("No et pots desactivar a tu mateix", codi="desactivar_se")
    if user.id == current_user.id:
        raise NoPermes("No et pots esborrar a tu mateix", codi="esborrar_se")


def _comprova_que_queda_un_admin_actiu(db: Session, user: User, despres: dict | None) -> None:
    """Regla única: cap operació pot deixar un centre sense cap admin actiu, ni
    el programa sense cap superadmin actiu.

    `despres` és com quedarà l'usuari ({"active", "role", "institucio"}), o
    None si s'esborra. Si ara és un admin actiu (del seu centre o superadmin) i
    deixarà de ser-ho (es desactiva, s'esborra, se li treu el rol o canvia de
    centre), cal que n'hi quedi un altre d'actiu: al mateix centre, o un altre
    superadmin. El superadmin no compta com a admin de cap centre."""
    if not (user.active and user.role in (Rol.ADMIN, Rol.SUPER_ADMIN)):
        return
    continua_sent_admin = (
        despres is not None
        and despres["active"]
        and despres["role"] == user.role
        and despres["institucio"] == user.institucio
    )
    if continua_sent_admin:
        return
    if user.role == Rol.SUPER_ADMIN:
        candidats = UserRepository.list_all(db)
        error = NoPermes("Es quedaria sense cap superadmin actiu", codi="sense_superadmin_actiu")
    else:
        candidats = UserRepository.list_by_institucio(db, user.institucio)
        error = NoPermes(
            "El centre es quedaria sense cap admin actiu",
            codi="centre_sense_admin",
            params={"institucio": user.institucio},
        )
    if not any(u.id != user.id and u.active and u.role == user.role for u in candidats):
        raise error


def crea_usuari(
    db: Session, current_user: UsuariActual, username: str, password: str, institucio: str | None, role: str
) -> User:
    inicia_escriptura(db)
    role = role or Rol.USER
    _comprova_rol(role)
    institucio = institucio or current_user.institucio
    _comprova_institucio_existeix(institucio)
    if not current_user.es_super_admin:
        if institucio != current_user.institucio:
            raise NoPermes("No pots crear usuaris d'una altra institució", codi="crear_a_una_altra_institucio")
        if role == Rol.SUPER_ADMIN:
            raise NoPermes("No pots crear superadmins", codi="crear_superadmin")
    _comprova_nom_lliure(db, username)
    valida_contrasenya(password, username, institucio)

    user = UserRepository.create(
        db=db, username=username, password_hash=hash_password(password), institucio=institucio, role=role, active=True
    )
    db.commit()
    return user


_CAMPS_DE_SESSIO = ("role", "active", "institucio")


def edita_usuari(db: Session, current_user: UsuariActual, user_id: int, canvis: dict) -> User:
    """Aplica `canvis` (username, role, active, institucio, password; els que
    siguin None no es toquen). La contrasenya pròpia, no: es canvia des del
    perfil, que demana l'actual (una sessió robada no la pot canviar)."""
    inicia_escriptura(db)
    user = _usuari_a_gestionar(db, user_id, current_user)
    if canvis.get("password") and user.id == current_user.id:
        raise NoPermes(
            "La teva contrasenya es canvia des del perfil, amb l'actual", codi="contrasenya_propia_al_perfil"
        )
    if user.role == Rol.SUPER_ADMIN:
        raise NoPermes("No es pot editar el superadmin", codi="superadmin_no_editable")
    comprova_no_protegit(user.username, current_user)
    if not current_user.es_super_admin:
        if canvis.get("institucio") and canvis["institucio"] != current_user.institucio:
            raise NoPermes("No pots canviar la institució", codi="canviar_institucio")
        if canvis.get("role") == Rol.SUPER_ADMIN:
            raise NoPermes("No pots assignar el rol superadmin", codi="assignar_superadmin")
    if canvis.get("role"):
        _comprova_rol(canvis["role"])

    if canvis.get("username") is not None:
        _comprova_nom_lliure(db, canvis["username"], excepte=user)

    updates = {camp: canvis[camp] for camp in ("username", "role", "active") if canvis.get(camp) is not None}
    if canvis.get("institucio") is not None:
        _comprova_institucio_existeix(canvis["institucio"])
        updates["institucio"] = canvis["institucio"]
    if canvis.get("active") is False:
        _comprova_que_no_es_treu_a_si_mateix(user, current_user, "desactivar")
    _comprova_que_queda_un_admin_actiu(
        db,
        user,
        {
            camp: canvis[camp] if canvis.get(camp) is not None else getattr(user, camp)
            for camp in ("active", "role", "institucio")
        },
    )
    password = canvis.get("password")
    if password:
        valida_contrasenya(
            password, canvis.get("username") or user.username, canvis.get("institucio") or user.institucio
        )
        updates["password_hash"] = hash_password(password)
    # Una contrasenya nova, un altre rol o centre, o una desactivació tanquen
    # totes les sessions obertes de l'usuari (també si després es reactiva)
    if password or any(updates.get(camp, getattr(user, camp)) != getattr(user, camp) for camp in _CAMPS_DE_SESSIO):
        updates["versio_sessio"] = (user.versio_sessio or 0) + 1

    UserRepository.update(db, user, **updates)
    db.commit()
    return user


def desactiva_usuari(db: Session, current_user: UsuariActual, user_id: int) -> None:
    inicia_escriptura(db)
    user = _usuari_a_gestionar(db, user_id, current_user)
    comprova_no_protegit(user.username, current_user)
    _comprova_que_no_es_treu_a_si_mateix(user, current_user, "desactivar")
    _comprova_que_queda_un_admin_actiu(db, user, {"active": False, "role": user.role, "institucio": user.institucio})
    UserRepository.update(db, user, active=False, versio_sessio=(user.versio_sessio or 0) + 1)
    db.commit()


def elimina_usuari(db: Session, current_user: UsuariActual, user_id: int) -> None:
    """Només el superadmin (la ruta ho exigeix)."""
    inicia_escriptura(db)
    user = _usuari_a_gestionar(db, user_id, current_user)
    _comprova_que_no_es_treu_a_si_mateix(user, current_user, "esborrar")
    _comprova_que_queda_un_admin_actiu(db, user, None)
    UserRepository.delete(db, user)
    db.commit()
