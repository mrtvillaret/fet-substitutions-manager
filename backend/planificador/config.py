"""
Configuració del planificador d'exàmens d'un centre, tal com la fan servir
generar, analitzar i recalcular el cost: es llegeix d'un sol lloc.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy.orm import Session

import rellotge
from configuracio.repositories import ConfiguracioRepository
from configuracio_examens.repositories import ConfiguracioExamenRepository
from database import get_data_db_session
from horari.repositories import XMLVersionRepository
from planificador import restriccions
from planificador.alliberaments import (
    _build_slots_valids_from_alliberaments,
    _build_slots_valids_per_data,
    _merge_slots_valids,
    _selected_dates_from_alliberaments,
)
from planificador.compartit.constants import DEFAULT_DURADA_TITULAR
from planificador.compartit.dates import data_calendari
from planificador.compartit.missatges import missatge
from planificador.compartit.nivells import NivellsDelsGrups
from planificador.documents import (
    alliberaments_amb_dates,
    data_desada,
    document_iso,
    llegeix_alliberaments,
    llegeix_dates,
)
from planificador.examens import nivells_dels_grups, nivells_master
from planificador.motor.durades import enter_positiu
from planificador.motor.durades import examen as hores_examen
from planificador.repositories import (
    SCHEDULER_DURADA_EXAMEN_KEY,
    SCHEDULER_DURADA_KEY,
    SCHEDULER_DURADES_GRUPS_KEY,
    SCHEDULER_NIVELLS_KEY,
    CostProfessorRepository,
    llegeix_json,
)
from prioritats.repositories import NoSubstituirRepository


@dataclass
class ConfigPlanificador:
    config: dict  # assignacions d'exàmens per nivell (per al motor)
    restriccions: dict
    durada_titular: int  # hores que el titular vigila (general)
    durada_examen: int  # hores que dura l'examen per a l'alumnat (general)
    nivells_configurats: list
    nivells_master: list
    dates_configurades: list[date]
    alliberaments: dict  # per nivell: dates, hores sense classe i d'inici
    durades_per_sessio: dict  # hores de vigilància de cada examen amb durada pròpia
    durades_examen_per_sessio: dict  # hores d'examen (≥ les de vigilància)
    no_substituir: frozenset  # la llista vigent a la data de l'horari del planificador
    docents_fora: frozenset  # els de l'horari que no surten al gestor
    # El nivell de cada grup: les taules de la configuració d'exàmens (també dins de `config`)
    nivells_dels_grups: NivellsDelsGrups = field(default_factory=NivellsDelsGrups)

    def durada_examen_de(self, examen: str) -> int:
        """Hores que dura un examen per a l'alumnat (la regla única de `motor/durades.py`)."""
        return hores_examen(
            examen, self.durades_examen_per_sessio, self.durades_per_sessio, self.durada_examen, self.durada_titular
        )

    def nivells_actius(self, demanats: list[str] | None = None) -> list[str]:
        return demanats or self.nivells_configurats or self.nivells_master

    def avisos(self, nivells: list | None = None) -> list:
        """Avisos de la configuració que la pantalla mostra amb el resultat:
        - sense cap alliberament definit, cada nivell actiu (`nivells`): l'anàlisi
          el considera lliure tot el dia (availability._nivell_alliberat_a_slot;
          no es canvia, només s'avisa);
        - si n'hi ha, cada nivell actiu que hi surt però no té cap hora «a»:
          l'anàlisi no el considera lliure a cap hora (tampoc no es canvia);
        - cada grup de les assignacions que no és a cap nivell (els seus
          exàmens no es planifiquen; no es dedueix el nivell del nom)."""
        avisos = []
        if not self.alliberaments:
            avisos += [missatge("nivell_sense_hores_alliberades", nivell=nivell) for nivell in nivells or []]
        else:
            avisos += [
                missatge("nivell_alliberaments_sense_hores", nivell=nivell)
                for nivell in nivells or []
                if nivell in self.alliberaments and not _te_alguna_hora_alliberada(self.alliberaments[nivell])
            ]
        return avisos + self.avisos_de_grups()

    def avisos_de_grups(self) -> list:
        """Un avís per a cada grup sense nivell de les assignacions que no es
        planifiquen (cap dels seus grups és a cap nivell), amb les seves
        assignatures (també al diàleg de no viable i a l'anàlisi)."""
        per_grup: dict[str, list] = {}
        for assignatura, dades in (self.config.get("assignatures") or {}).items():
            for assignacio in dades.get("assignacions", []):
                text = assignacio.get("grup") or ""
                if self.nivells_dels_grups.nivells(text):
                    continue  # es planifica amb el nivell dels grups coneguts
                for grup in self.nivells_dels_grups.sense_nivell(text):
                    noms = per_grup.setdefault(grup, [])
                    if assignatura not in noms:
                        noms.append(assignatura)
        return [
            missatge("grup_sense_nivell", grup=grup, assignatures=sorted(noms))
            for grup, noms in sorted(per_grup.items())
        ]

    def dates(self, demanades: list[date] | None, nivells: list[str]) -> list[date]:
        """Les dates dels alliberaments dels nivells si n'hi ha; si no, les
        demanades o les desades a la configuració."""
        return (
            _selected_dates_from_alliberaments(self.alliberaments, nivells)
            or demanades
            or self.dates_configurades
            or []
        )


def _te_alguna_hora_alliberada(dades) -> bool:
    """Si algun dia del nivell té una hora «a» (la mateixa marca que mira
    availability._nivell_alliberat_a_slot)."""
    config = dades.get("config") if isinstance(dades, dict) else None
    if not isinstance(config, dict):
        return False
    return any(
        isinstance(marques, dict) and marques.get("a") is True
        for hores in config.values()
        if isinstance(hores, dict)
        for marques in hores.values()
    )


def _durades(db: Session) -> tuple[dict, dict]:
    """(vigilància, examen) per assignatura, dels grups de durada."""
    vigilancia, examen = {}, {}
    for grup in llegeix_json(db, SCHEDULER_DURADES_GRUPS_KEY, None) or []:
        for assignatura in grup.get("assignatures", []):
            vigilancia[assignatura] = grup.get("durada", 1)
            # Sense durada d'examen (absent o buida), la del grup, com la pantalla (duradaExamen.js)
            examen[assignatura] = grup.get("durada_examen") or grup.get("durada", 1)
    return vigilancia, examen


def _config_dels_motors(assignacions, taules: NivellsDelsGrups) -> dict:
    """Les assignacions per assignatura i les taules dels nivells, com les
    llegeixen els motors."""
    config = {"assignatures": {}, **taules.a_config()}
    for a in assignacions:
        nom = a.get("assignatura") if isinstance(a, dict) else a.assignatura
        if nom not in config["assignatures"]:
            config["assignatures"][nom] = {"assignacions": []}
        config["assignatures"][nom]["assignacions"].append(
            {
                "grup": a.get("grup") if isinstance(a, dict) else a.grup,
                "titular": a.get("titular") if isinstance(a, dict) else a.titular or "",
                "aula": a.get("aula") if isinstance(a, dict) else a.aula or "",
            }
        )
    return config


def llegeix_config(institucio: str) -> ConfigPlanificador:
    with get_data_db_session(institucio, lectura=True) as db:
        durada = ConfiguracioRepository.get(db, SCHEDULER_DURADA_KEY)
        durada_titular = int(durada) if durada else DEFAULT_DURADA_TITULAR
        durada_examen = enter_positiu(ConfiguracioRepository.get(db, SCHEDULER_DURADA_EXAMEN_KEY)) or durada_titular
        durades_per_sessio, durades_examen_per_sessio = _durades(db)
        alliberaments = llegeix_alliberaments(db)
        nivells_configurats = llegeix_json(db, SCHEDULER_NIVELLS_KEY, [])
        nivells_de_la_configuracio = nivells_master(db)  # una sola lectura de la configuració d'exàmens
        nivells = nivells_configurats or nivells_de_la_configuracio
        dates_configurades = llegeix_dates(db)
        # «No substituir», el de la mateixa data que l'horari (XML) del
        # planificador: la primera data planificada o, sense dates, avui.
        dates = _selected_dates_from_alliberaments(alliberaments, nivells) or dates_configurades
        taules = nivells_dels_grups(db)
        return ConfigPlanificador(
            config=_config_dels_motors(ConfiguracioExamenRepository.get_all(db), taules),
            # El motor rep els costos dels professors amb les restriccions
            restriccions={**restriccions.llegeix(db), "costos_professors": CostProfessorRepository.costos(db)},
            durada_titular=durada_titular,
            durada_examen=durada_examen,
            nivells_configurats=nivells_configurats,
            nivells_master=nivells_de_la_configuracio,
            dates_configurades=dates_configurades,
            alliberaments=alliberaments,
            durades_per_sessio=durades_per_sessio,
            durades_examen_per_sessio=durades_examen_per_sessio,
            no_substituir=NoSubstituirRepository.vigents_a(db, _data_de_referencia(dates)),
            docents_fora=frozenset(ConfiguracioRepository.docents_fora(db)),
            nivells_dels_grups=taules,
        )


class ConfigMotor:
    """Projecció textual de la configuració que consumeix el motor."""

    def __init__(self, cfg: ConfigPlanificador):
        self._cfg = cfg
        self.alliberaments = document_iso(cfg.alliberaments)
        self.restriccions = document_iso(cfg.restriccions)

    def __getattr__(self, camp: str):
        return getattr(self._cfg, camp)

    def dates(self, demanades: list[str] | None, nivells: list[str]) -> list[str]:
        dates = [data for valor in demanades or [] if (data := data_calendari(valor))]
        return document_iso(self._cfg.dates(dates, nivells))


def carrega_config(institucio: str) -> ConfigMotor:
    """Punt d’entrada de la configuració per al recàlcul del motor."""
    return ConfigMotor(llegeix_config(institucio))


def deriva_restriccions(
    restriccions: dict,
    alliberaments: dict,
    nivells: list[str],
    dies: list[str],
    dia_a_data: Mapping[str, Sequence[date | str]],
    hores: list[str],
) -> None:
    """Afegeix a les restriccions dures les que surten dels alliberaments: on
    pot començar l'examen de cada nivell (per dia i per data) i les dates de
    cada nivell."""
    dures = restriccions.setdefault("restriccions_dures", {})
    derivats = _build_slots_valids_from_alliberaments(
        alliberaments_cfg=alliberaments,
        nivells_actius=nivells,
        dies_utilitzar=dies,
        dia_a_data=dia_a_data,
        hores_disponibles=hores,
    )
    dures["slots_valids_per_nivell"] = _merge_slots_valids(dures.get("slots_valids_per_nivell") or {}, derivats)
    dates_per_nivell = {
        niv: [d for d in (alliberaments.get(niv) or {}).get("dates", []) if isinstance(d, (date, str))]
        for niv in (nivells or [])
        if isinstance((alliberaments or {}).get(niv), dict) and (alliberaments[niv].get("dates") or [])
    }
    if dates_per_nivell:
        dures["dates_per_nivell"] = dates_per_nivell
    slots_per_data = _build_slots_valids_per_data(alliberaments, nivells, hores)
    if slots_per_data:
        dures["slots_valids_iso_per_nivell"] = slots_per_data


def aplica_restriccions_derivades(
    restriccions: dict,
    alliberaments: dict,
    nivells: list[str],
    dies: list[str],
    dia_a_data_iso: dict[str, list[str] | str],
    hores: list[str],
) -> None:
    """El motor del recàlcul demana les restriccions a partir de dades textuals."""
    dates = {
        dia: [data_desada(d) for d in ([valors] if isinstance(valors, str) else valors)]
        for dia, valors in dia_a_data_iso.items()
    }
    deriva_restriccions(restriccions, alliberaments_amb_dates(alliberaments), nivells, dies, dates, hores)
    restriccions["restriccions_dures"] = document_iso(restriccions["restriccions_dures"])


def _data_de_referencia(dates: list[date]) -> date:
    """La data de l'horari del planificador: la primera de les planificades;
    sense dates, avui."""
    dates = sorted(d for d in (dates or []) if d)
    return dates[0] if dates else rellotge.avui()


def horari_de_la_planificacio(institucio: str, dates: list[date] | None = None) -> dict:
    """Quin horari (XML) fa servir el planificador: el vigent a la primera de
    les dates planificades (les donades o, si no, les desades); sense dates,
    el d'avui. També si les dates cauen en més d'un horari: es planifica amb
    el de la primera i cal avisar-ho."""
    if not dates:
        cfg = llegeix_config(institucio)
        dates = cfg.dates(None, cfg.nivells_actius())
    dates = sorted(d for d in (dates or []) if d)
    referencia = _data_de_referencia(dates)
    with get_data_db_session(institucio, lectura=True) as db:
        versions = {}
        for d in dates or [referencia]:
            versio = XMLVersionRepository.vigent(db, d)
            if versio and versio.id not in versions:
                versions[versio.id] = versio
    inicis = sorted(v.data_inici for v in versions.values())
    return {
        "data_referencia": referencia,
        "sense_dates": not dates,
        "versio_des_de": inicis[0] if inicis else None,
        # Data en què comença un altre horari dins les dates planificades
        "canvi_horari": inicis[1] if len(inicis) > 1 else None,
    }


def data_referencia(institucio: str) -> date:
    """La data de l'horari del planificador (primera data planificada o avui)."""
    return horari_de_la_planificacio(institucio)["data_referencia"]
