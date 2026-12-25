"""Les dades dels informes de direcció i per professor, sense HTTP ni PDF.
Els recomptes són al mòdul comú `recomptes/`; aquí s'ajunten per a cada
informe, amb el que només fan servir els informes (nivells, mesos, idioma).
"""

import logging
from collections.abc import Collection
from datetime import date
from pathlib import Path

from sqlalchemy.orm import Session

from configuracio.repositories import ConfiguracioRepository
from horari.domain import Dia
from pdf.repositories import InformesRepository, PreferenciesPdfRepository
from recomptes.services import (
    absencies_i_serveis,
    dades_professors,  # noqa: F401 (el servei de l'informe per professor)
    en_ordre_de_franges,
    franges_de_l_horari,
    impacte_per_grup,
    mesos_de,
    per_dia_i_hora,
    per_mes,
    per_professor_i_mes,
    professors_absencies,
    professors_substitucions,
    resum,
    substitucions_fetes,
    substitucions_reals,
)
from textos import normalitzar_hora
from vigilancies.repositories import VigilanciaRepository

log = logging.getLogger(__name__)

# Noms de mes per idioma. El render del PDF no re-tradueix: mostra aquestes etiquetes
# tal qual i n'abreuja els 3 primers caràcters (Novembre→Nov, Noviembre→Nov, November→Nov).
MESOS = {
    "ca": {
        1: "Gener",
        2: "Febrer",
        3: "Març",
        4: "Abril",
        5: "Maig",
        6: "Juny",
        7: "Juliol",
        8: "Agost",
        9: "Setembre",
        10: "Octubre",
        11: "Novembre",
        12: "Desembre",
    },
    "es": {
        1: "Enero",
        2: "Febrero",
        3: "Marzo",
        4: "Abril",
        5: "Mayo",
        6: "Junio",
        7: "Julio",
        8: "Agosto",
        9: "Septiembre",
        10: "Octubre",
        11: "Noviembre",
        12: "Diciembre",
    },
    "en": {
        1: "January",
        2: "February",
        3: "March",
        4: "April",
        5: "May",
        6: "June",
        7: "July",
        8: "August",
        9: "September",
        10: "October",
        11: "November",
        12: "December",
    },
    "it": {
        1: "Gennaio",
        2: "Febbraio",
        3: "Marzo",
        4: "Aprile",
        5: "Maggio",
        6: "Giugno",
        7: "Luglio",
        8: "Agosto",
        9: "Settembre",
        10: "Ottobre",
        11: "Novembre",
        12: "Dicembre",
    },
}

# Professors de les taules professor × mes de l'informe de direcció
MAX_PROFESSORS_PER_MES = 20


def dades_direccio(
    db: Session,
    data_inici: date,
    data_final: date,
    hores_xml: list[str],
    lang: str = "ca",
    hores: Collection[str] | None = None,
) -> dict:
    """Tot el que dibuixa l'informe de direcció: les absències, els serveis i
    la cobertura (absencies_i_serveis) i les substitucions fetes de cada
    professor (substitucions_fetes, de tots els tipus). Amb `hores`, només
    les d'aquestes franges (el filtre per hores d'Estadístiques)."""
    reals = substitucions_reals(db, data_inici, data_final, hores)
    subs_reals = absencies_i_serveis(reals)
    fetes = substitucions_fetes(db, data_inici, data_final, hores)
    mesos_nom = MESOS.get(lang, MESOS["ca"])
    # Només les absències cobertes que toquen l'interval
    total_baixes = InformesRepository.compta_absencies_cobertes(db, data_inici, data_final)

    mesos = per_mes(subs_reals, mesos_nom)
    # També els mesos amb només substitucions fetes (p. ex. vigilàncies)
    mesos_ordenats = mesos_de(subs_reals + fetes, mesos_nom)
    absencies = professors_absencies(subs_reals)
    substitucions = professors_substitucions(fetes)
    per_hora, per_dia_hora = per_dia_i_hora(subs_reals)
    per_professor_mes_abs, per_professor_mes_serv, per_substitut_mes = per_professor_i_mes(
        subs_reals,
        fetes,
        [p["nom"] for p in absencies[:MAX_PROFESSORS_PER_MES]],
        [p["nom"] for p in substitucions[:MAX_PROFESSORS_PER_MES]],
        mesos_ordenats,
        mesos_nom,
    )
    return {
        "stats": resum(subs_reals, total_baixes),
        "per_mes": mesos,
        "professors_absencies": absencies,
        "professors_substitucions": substitucions,
        "per_hora": per_hora,
        "per_dia_hora": per_dia_hora,
        "per_professor_mes_abs": per_professor_mes_abs,
        "per_professor_mes_serv": per_professor_mes_serv,
        "per_substitut_mes": per_substitut_mes,
        "mesos_ordenats": mesos_ordenats,
        "hores_ordre": hores_xml,
        "grups_data": impacte_per_grup(subs_reals, mesos_ordenats, mesos_nom),
    }


# ===== Dades comunes dels dos informes =====


def idioma(db: Session) -> str:
    try:
        return ConfiguracioRepository.get(db, "idioma") or "ca"
    except Exception:
        log.warning("No s'ha pogut llegir l'idioma del centre", exc_info=True)
        return "ca"


def nom_centre(db: Session, institucio: str) -> str:
    """Retorna el nom visible de la institució des de la config, o el slug si no hi ha."""
    try:
        name = ConfiguracioRepository.get(db, "institucio_display_name")
        return name or institucio
    except Exception:
        log.warning("No s'ha pogut llegir el nom del centre", exc_info=True)
        return institucio


def hores_triades_en_ordre(
    db: Session, institucio: str, data_inici: date, data_final: date, hores: Collection[str]
) -> list[str]:
    """Les hores del filtre en l'ordre de les franges de l'horari de
    l'interval, com les mostra Estadístiques."""
    return en_ordre_de_franges(hores, franges_de_l_horari(db, institucio, data_inici, data_final))


def hores_xml(institucio: str, data: date) -> list[str]:
    """Totes les hores (normalitzades) de l'horari vigent a `data`, en l'ordre
    de l'XML, de tots els professors (abans, les del primer que en tenia:
    una franja només d'un altre professor no hi era)."""
    dia = Dia.del_centre(data, institucio)
    if not dia.xml_path or not Path(dia.xml_path).exists():
        return []
    try:
        hores = dia.horari_amb_tothom.hores
    except Exception:
        log.warning("No s'ha pogut calcular l'ordre de les hores", exc_info=True)
        return []
    return list(dict.fromkeys(h for h in map(normalitzar_hora, hores) if h))


def desa_preferencies(db: Session, preferencies: dict) -> None:
    """Totes les preferències PDF es desen en una sola transacció."""
    PreferenciesPdfRepository.update(db, preferencies)
    db.commit()


def preferencies(db) -> dict:
    """Preferències del PDF del centre de la sessió."""
    return PreferenciesPdfRepository.get_all(db)


def compta_vigilancies_sense_nivell(db: Session, data_inici: date, data_final: date) -> int:
    """Recompte per al selector de nivells del PDF."""
    return VigilanciaRepository.compta_sense_nivell(db, data_inici, data_final)
