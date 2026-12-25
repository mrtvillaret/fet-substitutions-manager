"""Professors actius segons l'XML d'avui, fora de les lectures de l'horari."""

import logging
import time
from datetime import date
from pathlib import Path
from threading import Lock

from sqlalchemy.orm import Session

import rellotge
from configuracio.repositories import ConfiguracioRepository
from database import get_data_db_session
from horari.context import _resolve_xml_path
from horari.docents import treu_docents_sense_dades
from horari.lector import GestorHorariWeb
from horari.repositories import ProfessorRepository

_ultim_dia: dict[str, date] = {}
_ultim_error: dict[str, float] = {}
# Un bloqueig per centre: la sincronització d'un centre no fa esperar els altres
_locks: dict[str, Lock] = {}
_locks_lock = Lock()
# Després d'un error, segons fins al reintent: no es rellegeix un XML il·legible
# a cada petició ni s'omple el registre d'avisos.
REINTENT_DESPRES_D_ERROR = 300

log = logging.getLogger(__name__)


def sincronitza_professors(db: Session, institucio: str) -> list[str]:
    """Mateixa sessió i transacció que el canvi de versió; commit del servei.

    Només necessita els professors: no llegeix grups ni abreviatures i no
    obre sessions paral·leles. Els que no surten al gestor no hi entren.
    Els noms que ja no surten enlloc s'esborren, i es retornen.
    """
    data = rellotge.avui()
    path = _resolve_xml_path(institucio, data, db=db)
    if path and Path(path).exists():  # si no, centre encara sense horari (la pantalla permet pujar-lo)
        horari = GestorHorariWeb(path, ConfiguracioRepository.docents_fora(db))
        ProfessorRepository.sync_from_xml(db, horari.professors, data_sync=data)
    return treu_docents_sense_dades(db, institucio)


def _lock_de(institucio: str) -> Lock:
    with _locks_lock:
        return _locks.setdefault(institucio, Lock())


def _cal_sincronitzar(institucio: str, data: date) -> bool:
    if _ultim_dia.get(institucio) == data:
        return False
    error = _ultim_error.get(institucio)
    return error is None or time.monotonic() - error >= REINTENT_DESPRES_D_ERROR


def sincronitza_un_cop_al_dia(institucio: str) -> None:
    """La primera petició de cada dia, també amb la memòria cau calenta.

    La marca només avança després del commit. Un error (p. ex. un XML vigent
    il·legible) no fa fallar la petició: queda al registre i es reintenta al cap
    de REINTENT_DESPRES_D_ERROR segons. Així el centre no queda bloquejat i es
    pot pujar un XML nou per arreglar-ho. El bloqueig (un per centre) evita
    duplicar la feina; la resta de peticions del dia no l'agafen.
    """
    if not _cal_sincronitzar(institucio, rellotge.avui()):
        return
    with _lock_de(institucio):
        # Un altre fil pot haver-ho fet mentre s'esperava el bloqueig
        data = rellotge.avui()
        if not _cal_sincronitzar(institucio, data):
            return
        try:
            with get_data_db_session(institucio) as db:
                sincronitza_professors(db, institucio)
                db.commit()
        except Exception:
            # Les prioritats (més avall) són de la BD: es carreguen igualment.
            _ultim_error[institucio] = time.monotonic()
            log.warning("No s'han pogut sincronitzar els professors de l'XML vigent", exc_info=True)
        else:
            _ultim_error.pop(institucio, None)
            _ultim_dia[institucio] = data
