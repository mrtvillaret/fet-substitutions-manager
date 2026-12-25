"""
Gestió de professors alliberats millorada amb estadístiques
"""

import logging

from config import constants
from i18n_setup import translate as _

log = logging.getLogger(__name__)


# Professors alliberats: un professor que es queda sense alumnes encara que el
# seu grup tingui classe (p.ex. en una optativa amb diversos professors, un
# altre es queda els alumnes per fer un taller). Es desen a la mateixa llista
# per hora que els grups sense classe, amb aquest prefix, perquè arribin a tots
# els llocs on ja es consulten els grups alliberats.
PREFIX_PROFESSOR = "professor:"
# Activitats sense grup (p.ex. Reforç, un equip docent) que es poden alliberar:
# alliberen tots els professors que la fan a aquella hora.
PREFIX_ACTIVITAT = "activitat:"
# Un professor que, per defecte, està alliberat (p.ex. un reforç sense alumnes)
# però que un dia concret no ho està (aquell dia el reforç sí té alumnes).
PREFIX_OCUPAT = "ocupat:"


def clau_professor(professor: str) -> str:
    return PREFIX_PROFESSOR + professor


def es_clau_professor(valor) -> bool:
    return isinstance(valor, str) and valor.startswith(PREFIX_PROFESSOR)


def clau_activitat(activitat: str) -> str:
    return PREFIX_ACTIVITAT + activitat


def es_clau_activitat(valor) -> bool:
    return isinstance(valor, str) and valor.startswith(PREFIX_ACTIVITAT)


def clau_ocupat(professor: str) -> str:
    return PREFIX_OCUPAT + professor


def es_clau_ocupat(valor) -> bool:
    return isinstance(valor, str) and valor.startswith(PREFIX_OCUPAT)


def ocupats_de(valors) -> list:
    """Els professors que aquell dia no estan alliberats (encara que per defecte ho estiguin)."""
    return [v[len(PREFIX_OCUPAT) :] for v in (valors or []) if es_clau_ocupat(v)]


def nomes_grups(valors) -> list:
    """Els grups sense classe d'una hora, sense els professors ni les activitats alliberats."""
    return [
        v for v in (valors or []) if not es_clau_professor(v) and not es_clau_activitat(v) and not es_clau_ocupat(v)
    ]


def activitats_de(valors) -> list:
    """Les activitats alliberades d'una hora."""
    return [v[len(PREFIX_ACTIVITAT) :] for v in (valors or []) if es_clau_activitat(v)]


def professors_de(valors) -> list:
    """Els professors alliberats d'una hora."""
    return [v[len(PREFIX_PROFESSOR) :] for v in (valors or []) if es_clau_professor(v)]


def sense_classe(professor: str, grup: str, grups_hora) -> bool:
    """Si un professor que tenia una activitat a aquella hora no la té: perquè
    el seu grup està sense classe o perquè ell està alliberat (directament o
    per una activitat alliberada: es resol a professors en llegir els
    alliberats del dia, veure GrupsAlliberatsRepository.get_by_date)."""
    if not grups_hora:
        return False
    if grup and grup in grups_hora:
        return True
    return clau_professor(professor or "") in grups_hora


class GestorAlliberats:
    """Els professors disponibles d'una hora: alliberats (sense classe) i amb una
    activitat de les prioritats sense grup (p. ex. una guàrdia)."""

    def __init__(self, gestor_horari):
        self.horari = gestor_horari

    def get_tots_disponibles(self, dia: str, hora: str, grups_sense_classe: set[str]) -> list[tuple[str, str, str]]:
        """Tots els professors disponibles per substituir: primer els
        alliberats i després els que fan una activitat de les prioritats (els
        que ja surten com a alliberats, un sol cop). [(professor, tipus, detall), ...]"""
        alliberats = self.get_alliberats(dia, hora, grups_sense_classe)
        ja_alliberats = {prof for prof, _tipus, _detall in alliberats}
        return alliberats + [d for d in self.get_disponibles_forat(dia, hora) if d[0] not in ja_alliberats]

    def get_alliberats(self, dia: str, hora: str, grups_sense_classe: set[str]) -> list[tuple[str, str, str]]:
        """
        Retorna professors alliberats per grups sense classe
        Returns: [(professor, "alliberat", "tenia Assignatura - Grup"), ...]
        """
        alliberats: list[tuple[str, str, str]] = []

        if not grups_sense_classe:
            return alliberats

        hora_data = self.horari.horari.get(dia, {}).get(hora, {})

        for professor, activitat in hora_data.items():
            grup = activitat.get("grup", "")
            assignatura = activitat.get("assignatura", "")
            # Sense grup, només compta si té alguna activitat (alliberada)
            if (grup or assignatura) and sense_classe(professor, grup, grups_sense_classe):
                # Incloure l'assignatura original en el detall
                if assignatura and grup:
                    detall = _("tenia {assignatura} - {grup}").format(assignatura=assignatura, grup=grup)
                elif assignatura:  # activitat sense grup (p.ex. Reforç)
                    detall = _("tenia {assignatura}").format(assignatura=assignatura)
                else:
                    detall = _("Grup {grup}").format(grup=grup)
                alliberats.append((professor, "alliberat", detall))

        return alliberats

    def get_disponibles_forat(self, dia: str, hora: str) -> list[tuple[str, str, str]]:
        """
        Retorna professors amb forat/guàrdia amb el tipus correcte
        Returns: [(professor, tipus_real, assignatura), ...]
        """

        disponibles = []
        hora_data = self.horari.horari.get(dia, {}).get(hora, {})

        for professor, activitat in hora_data.items():
            assignatura = activitat.get("assignatura", "Forat")
            grup = activitat.get("grup", "")

            # Professor disponible si:
            # Té activitat de PRIORITATS (Guàrdia, WEB, Informàtica...) SENSE grup assignat
            es_prioritat_sense_grup = assignatura in constants.PRIORITATS and not grup

            if es_prioritat_sense_grup:
                disponibles.append((professor, assignatura.strip(), assignatura))

        return disponibles
