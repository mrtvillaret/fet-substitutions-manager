"""
La regla de les substitucions encadenades, en un sol lloc: un substitut que a
aquella hora feia una activitat de les prioritats que no és a «No substituir»
(p.ex. Guàrdia) la deixa sense fer, i se'n crea una substitució (ENCADENADA).
La fan servir el motor (substitucions/assignacio.py) i, després de triar un
substitut a mà o de posar o treure absències, reconcilia_encadenades: cada
substitut que deixa una activitat que cal cobrir en té una (pendent: el
substitut no es posa sol) i la que ja no cal s'esborra.
"""

import logging
import re
from datetime import date

from config import constants
from i18n_setup import translate
from prioritats.repositories import NoSubstituirRepository
from substitucions.files import FilaSubstitucio
from substitucions.repositories import SubstitucioRepository

log = logging.getLogger(__name__)


def activitat_encadenada(tipus_substitut: str, no_substituir: frozenset[str]) -> str | None:
    """L'activitat que deixa un substitut, si cal una encadenada; si no, None.
    `tipus_substitut` és el text desat a la fila: l'activitat va entre
    parèntesis («disponible (Guàrdia)»); un alliberat («alliberat (tenia…)»)
    o una vigilància no en fan cap. `no_substituir`: la llista vigent el dia
    de la fila."""
    if not tipus_substitut:
        return None
    match = re.search(r"\(([^)]+)\)", tipus_substitut)
    if match:
        activitat = match.group(1)
    else:
        # Formats antics, sense parèntesis
        activitat = tipus_substitut.split(" (")[0]
    return activitat if cal_encadenada(activitat, no_substituir) else None


def cal_encadenada(activitat: str, no_substituir: frozenset[str]) -> bool:
    """La regla: l'activitat que deixa un substitut en fa una encadenada si és
    de les prioritats i no és a «No substituir» aquell dia."""
    return activitat in constants.PRIORITATS and activitat not in no_substituir


def desa_encadenada(db, data: date, hora: str, professor: str, activitat: str) -> None:
    """La fila ENCADENADA (sense substitut) de l'activitat que deixa `professor`."""
    SubstitucioRepository.create(
        db,
        {
            "data": data,
            "hora": hora,
            "professor_absent": professor,
            "assignatura": activitat,
            "grup": "",
            "tipus_absencia": "ENCADENADA",
        },
    )


def reconcilia_encadenades(db, data: date) -> dict:
    """Crea les encadenades que falten (sense substitut) i esborra les que ja
    no calen. Només un nivell, com el motor: el substitut d'una encadenada no
    en fa cap altra. Retorna {"creades": n, "esborrades": n}."""
    files = SubstitucioRepository.get_by_date(db, data)
    no_substituir = NoSubstituirRepository.vigents_a(db, data)
    cal = set()
    for fila in files:
        if fila.tipus_absencia == "ENCADENADA":
            continue
        substitut = (fila.substitut or "").strip()
        activitat = activitat_encadenada(fila.tipus_substitut or "", no_substituir)
        if substitut and activitat:
            cal.add((fila.hora, substitut, activitat))

    resum = {"creades": 0, "esborrades": 0}
    hi_son = set()
    for fila in files:
        if fila.tipus_absencia != "ENCADENADA":
            continue
        clau = (fila.hora, fila.professor_absent, fila.assignatura)
        if clau in cal and clau not in hi_son:
            hi_son.add(clau)
        else:
            SubstitucioRepository.delete(db, int(fila.id))
            resum["esborrades"] += 1

    for hora, professor, activitat in sorted(cal.difference(hi_son)):
        desa_encadenada(db, data, hora, professor, activitat)
        resum["creades"] += 1

    if resum["creades"] or resum["esborrades"]:
        log.debug(f"🔗 Encadenades {data}: {resum}")
    return resum


def avisos_encadenades(files: list[FilaSubstitucio], no_substituir: frozenset[str]) -> list[str]:
    """Avisa de l'activitat que deixa qui cobreix una encadenada.

    Només lectura: es manté el límit d'un nivell. La mateixa regla
    d'activitat encadenable serveix per generar i per avisar.
    `no_substituir`: la llista vigent el dia de les files.
    """
    avisos = []
    for fila in files:
        if fila.tipus_absencia != "ENCADENADA":
            continue
        substitut = (fila.substitut or "").strip()
        activitat = activitat_encadenada(fila.tipus_substitut or "", no_substituir)
        if substitut and activitat:
            avisos.append(
                translate(
                    "L'encadenada de les {hora} la cobreix {substitut}, que deixa sense cobrir {activitat}"
                ).format(hora=fila.hora, substitut=substitut, activitat=activitat)
            )
    return avisos
