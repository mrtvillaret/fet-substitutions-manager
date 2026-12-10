"""
Gestor d'horaris XML per al backend web - Llegeix configuració de SQLite
"""

import logging
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from database import get_data_db_session
from dates import LABORABLES
from grups.repositories import AbreviaturaGrupRepository, GrupsAmagatsRepository
from i18n_setup import translate as _
from textos import amb_abreviatura, nom_net, normalitzar_llista_grups

log = logging.getLogger(__name__)

# Els noms que es reconeixen per a cada dia de la setmana (0 = dilluns), sense
# accents ni majúscules: l'XML de FET només porta el nom del dia, no quin és.
DIES_PER_INDEX = (
    {"dilluns", "lunes", "monday", "lundi", "lunedi"},
    {"dimarts", "martes", "tuesday", "mardi", "martedi"},
    {"dimecres", "miercoles", "wednesday", "mercredi", "mercoledi"},
    {"dijous", "jueves", "thursday", "jeudi", "giovedi"},
    {"divendres", "viernes", "friday", "vendredi", "venerdi"},
    {"dissabte", "sabado", "saturday", "samedi", "sabato"},
    {"diumenge", "domingo", "sunday", "dimanche", "domenica"},
)

# El nom d'un dia laborable que l'XML no té (un dia sense classes), en l'idioma de l'XML.
_LABORABLES = {
    "ca": LABORABLES,
    "es": ("Lunes", "Martes", "Miércoles", "Jueves", "Viernes"),
    "en": ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday"),
    "fr": ("Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi"),
}


# El codi de cada dia de la setmana (0 = dilluns) per als avisos: la web el tradueix.
CODIS_DIES = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


@dataclass(frozen=True)
class RevisioDies:
    """Els dies d'un XML, tal com es llegiran (GestorHorariWeb.get_dia_name),
    per avisar-ne en pujar-lo. Els dies, amb els codis de CODIS_DIES."""

    falten: tuple[str, ...]  # laborables que l'XML no té (dies sense classes)
    per_ordre: bool  # cap nom reconegut: es llegeixen per ordre
    repetits: tuple[str, ...]  # dies de la setmana amb més d'un nom a l'XML (no s'admet)
    massa_dies: bool  # per ordre i més de set: no s'admet


def nom_dia_normalitzat(nom: str) -> str:
    sense_accents = unicodedata.normalize("NFKD", nom.casefold())
    return "".join(c for c in sense_accents if not unicodedata.combining(c)).strip()


class GestorHorariWeb:
    """Gestor d'horaris amb límit de professor i consolidació de grups múltiples - Versió Web"""

    # Els professors amb una absència coberta que s'han tret d'aquest horari
    # (absencia_coberta.domain.sense_absents_coberts); el de l'XML, cap
    absents_coberts: frozenset[str] = frozenset()
    sencer: "GestorHorariWeb"  # només en una vista d'un dia amb absències cobertes

    def __init__(self, xml_path: str, ultim_professor_subs: str | None = None, institucio: str | None = None):
        """
        Args:
            xml_path: Path al fitxer XML de FET
            ultim_professor_subs: Últim professor a considerar (límit). Si None, carrega tots.
            institucio: el centre de qui són els grups amagats i les abreviatures
                (de la seva BD). Sense, no se n'aplica cap (només l'XML).
        """
        self.xml_path = xml_path
        self.institucio = institucio
        self.ultim_professor_subs = ultim_professor_subs
        self.horari: dict[str, dict[str, dict[str, dict]]] = {}  # {dia: {hora: {professor: dades}}}
        self.professors: list[str] = []
        # Tots els professors de l'XML: sense el límit de l'«últim professor» i
        # amb els que tenen una absència coberta (el dia no els treu d'aquí)
        self.tots_professors: list[str] = []
        self.grups: set[str] = set()  # Grups visibles (tots menys els amagats; amb abreviatures)
        self.tots_grups: set[str] = set()  # TOTS els grups detectats a l'XML (per al selector)
        self.tots_grups_raw: set[str] = set()  # TOTS els grups detectats, versió RAW
        self.hores: list[str] = []  # Hores extretes del XML en ordre cronològic
        self.dies: list[str] = []  # Dies extrets del XML
        self._dies_per_nom: dict[int, str] = {}  # Dia de la setmana → dia de l'XML amb el nom reconegut
        self._idioma_dies = "ca"  # L'idioma dels noms dels dies de l'XML
        self._abreviatures_cache: dict[str, str] | None = None  # Cache d'abreviatures de la BD
        self._grups_amagats: set[str] | None = None  # Grups amagats (llista d'exclusió; buit = cap)
        self.carregar()

    def _carregar_grups_amagats_bd(self) -> set[str]:
        """Carrega la llista de grups amagats des de la BD (buit = no s'amaga cap)."""
        if self._grups_amagats is not None:
            return self._grups_amagats

        if not self.institucio:
            self._grups_amagats = set()
            return self._grups_amagats
        with get_data_db_session(self.institucio, lectura=True) as db:
            self._grups_amagats = set(GrupsAmagatsRepository.get_all(db))
            return self._grups_amagats

    def _carregar_abreviatures_bd(self) -> dict[str, str]:
        """Carrega abreviatures des de la base de dades SQLite"""
        if self._abreviatures_cache is not None:
            return self._abreviatures_cache

        if not self.institucio:
            self._abreviatures_cache = {}
            return self._abreviatures_cache
        with get_data_db_session(self.institucio, lectura=True) as db:
            abreviatures_list = AbreviaturaGrupRepository.get_all(db)
            # Convertir a diccionari {grups_originals: abreviatura}
            self._abreviatures_cache = {item["grups_originals"]: item["abreviatura"] for item in abreviatures_list}
            log.debug(f"✅ Carregades {len(self._abreviatures_cache)} abreviatures de grups des de BD")
            return self._abreviatures_cache

    def carregar(self):
        """Carrega l'horari des del XML amb consolidació de grups"""
        # Reinicialitza els atributs abans de carregar
        self.horari = {}
        self.professors = []
        self.tots_professors = []
        self.grups = set()
        self.tots_grups = set()
        self.tots_grups_raw = set()
        self.hores = []
        self.dies = []
        self._dies_per_nom = {}
        self._idioma_dies = "ca"

        # Grups amagats (llista d'exclusió; buit = no s'amaga cap)
        grups_amagats = self._carregar_grups_amagats_bd()

        tree = ET.parse(self.xml_path)
        root = tree.getroot()

        # Tots els professors de l'XML, en l'ordre de l'XML
        self.tots_professors = [nom for teacher in root.findall("Teacher") if (nom := nom_net(teacher.get("name", "")))]
        self.professors = self._professors_fins_al_limit(self.tots_professors)
        professors_set = set(self.professors)

        # Horari només dels professors seleccionats
        for teacher in root.findall("Teacher"):
            nom = nom_net(teacher.get("name", ""))
            if not nom or nom not in professors_set:
                continue
            for day in teacher.findall("Day"):
                horari_dia = self.horari.setdefault(day.get("name", "").strip(), {})
                for hour in day.findall("Hour"):
                    # Sense Subject: cadena buida (professor no al centre o hora lliure)
                    subject_elem = hour.find("Subject")
                    room_elem = hour.find("Room")
                    horari_dia.setdefault(hour.get("name", "").strip(), {})[nom] = {
                        "assignatura": nom_net(subject_elem.get("name", "")) if subject_elem is not None else "",
                        "grup": self._registra_grups(hour, grups_amagats),
                        "aula": nom_net(room_elem.get("name", "")) if room_elem is not None else "",
                        "tags": [nom_net(tag.get("name", "")) for tag in hour.findall("Activity_Tag")],
                    }

        # Dies i hores en l'ordre de l'XML
        self.dies = list(self.horari.keys())
        self._indexa_dies()
        self.hores = list(dict.fromkeys(hora for dia_hores in self.horari.values() for hora in dia_hores))

        log.debug(
            _("Horari carregat: {prof_count} professors, {grup_count} grups").format(
                prof_count=len(self.professors), grup_count=len(self.grups)
            )
        )

    def _professors_fins_al_limit(self, tots_professors: list[str]) -> list[str]:
        """Els professors fins a l'«últim professor» de la configuració, inclòs.
        Mateix nom net que els professors: el límit talla pel mateix lloc tant
        si el valor desat té espais com si no (l'ordre és el de l'XML)."""
        ultim_prof = nom_net(self.ultim_professor_subs)
        if not ultim_prof or ultim_prof not in tots_professors:
            log.debug(_("Sense límit de professor o '{professor}' no trobat").format(professor=ultim_prof))
            return tots_professors
        index_limit = tots_professors.index(ultim_prof) + 1
        log.debug(
            _("Aplicat límit de professor: fins '{professor}' ({count} professors)").format(
                professor=ultim_prof, count=index_limit
            )
        )
        return tots_professors[:index_limit]

    def _registra_grups(self, hour_elem, grups_amagats: set[str]) -> str:
        """Els grups d'una hora, amb l'abreviatura aplicada. Els apunta a
        `tots_grups` (tot el que apareix a l'XML, per al selector de
        configuració) i, si no són amagats, a `grups` (els visibles). Cap
        filtre per nom: l'amagat es mira sobre la versió RAW, estable davant
        canvis d'abreviatures."""
        raw = self._consolidar_students_raw(hour_elem)
        grups = amb_abreviatura(raw, self._carregar_abreviatures_bd()) if raw else ""
        if grups:
            self.tots_grups_raw.add(raw)
            self.tots_grups.add(grups)
            if raw not in grups_amagats:
                self.grups.add(grups)
        return grups

    def _consolidar_students_raw(self, hour_elem) -> str:
        """
        Retorna els grups RAW combinats per comes, SENSE aplicar abreviatures.
        Aquesta és la versió original abans del mapping.

        Exemples:
        - <Students name="1-BATX-A"/> + <Students name="1-BATX-B"/> → "1-BATX-A,1-BATX-B"
        - <Students name="4-ESO-A"/> + <Students name="4-ESO-B"/> + <Students name="4-ESO-C"/> → "4-ESO-A,4-ESO-B,4-ESO-C"
        """
        students_elements = hour_elem.findall("Students")

        if not students_elements:
            return ""

        if len(students_elements) == 1:
            # Un sol element, retorna tal com és
            return students_elements[0].get("name", "")

        # Múltiples elements: retorna separats per comes sense espais
        students_names = []
        for elem in students_elements:
            name = elem.get("name", "").strip()
            if name:  # Només noms no buits
                students_names.append(name)

        if not students_names:
            return ""

        if len(students_names) == 1:
            return students_names[0]

        # Retorna combinació RAW sense abreviatures, normalitzada (sense espais, ordenada)
        grups_combinats = ",".join(students_names)
        return normalitzar_llista_grups(grups_combinats)

    def _indexa_dies(self) -> None:
        """Un cop, en llegir l'XML: quin dia de la setmana és cada dia de l'XML
        pel nom (el primer si se'n repeteix un) i en quin idioma són els noms."""
        self._dies_per_nom = {}
        for nom in self.dies:
            for index, noms in enumerate(DIES_PER_INDEX):
                if nom_dia_normalitzat(nom) in noms:
                    self._dies_per_nom.setdefault(index, nom)
        reconeguts = {nom_dia_normalitzat(nom) for nom in self._dies_per_nom.values()}
        self._idioma_dies = next(
            (idioma for idioma, noms in _LABORABLES.items() if reconeguts & {nom_dia_normalitzat(n) for n in noms}),
            "ca",
        )

    def revisio_dies(self) -> RevisioDies:
        """El que s'ha de dir dels dies en pujar l'XML. Dos dies amb el mateix
        nom ja són un de sol (les hores s'ajunten en llegir-lo)."""
        noms_per_index: dict[int, set[str]] = {}
        for nom in self.dies:
            for index, noms in enumerate(DIES_PER_INDEX):
                if nom_dia_normalitzat(nom) in noms:
                    noms_per_index.setdefault(index, set()).add(nom)
        per_ordre = not self._dies_per_nom
        return RevisioDies(
            falten=() if per_ordre else tuple(CODIS_DIES[i] for i in range(5) if i not in self._dies_per_nom),
            per_ordre=per_ordre,
            repetits=tuple(CODIS_DIES[i] for i in sorted(noms_per_index) if len(noms_per_index[i]) > 1),
            massa_dies=per_ordre and len(self.dies) > 7,
        )

    def get_dia_name(self, weekday_index: int) -> str:
        """El nom del dia de l'XML per a un dia de la setmana (0 = dilluns ... 6 =
        diumenge). Una sola regla: el dia de l'XML amb aquest nom, sense mirar-ne
        la posició; si l'XML no el té, un nom que no hi és (dia sense classes, com
        el cap de setmana). Per posició només si l'XML no té cap nom reconegut: si
        en té algun, els que no es reconeixen queden sense classes."""
        if not 0 <= weekday_index <= 6:
            raise ValueError(_("Índex de dia invàlid: {index} (rang vàlid: 0-6)").format(index=weekday_index))

        if weekday_index in self._dies_per_nom:
            return self._dies_per_nom[weekday_index]
        if not self._dies_per_nom and weekday_index < len(self.dies):
            return self.dies[weekday_index]

        idioma = self._idioma_dies
        if weekday_index < 5:
            return _LABORABLES.get(idioma, _LABORABLES["ca"])[weekday_index]

        # Caps de setmana (5-6) que l'XML no té, en l'idioma de l'XML
        caps_setmana = {
            "ca": [_("Dissabte"), _("Diumenge")],
            "es": [_("Sábado"), _("Domingo")],
            "en": [_("Saturday"), _("Sunday")],
            "fr": [_("Samedi"), _("Dimanche")],
        }

        noms = caps_setmana.get(idioma, caps_setmana["ca"])  # Fallback a català

        return noms[weekday_index - 5]  # 5: Dissabte/Sábado/Saturday; 6: Diumenge/Domingo/Sunday

    def get_activitat(self, dia: str, hora: str, professor: str) -> dict | None:
        """Obté l'activitat d'un professor"""
        return self.horari.get(dia, {}).get(hora, {}).get(professor)

    def get_jornada_professor(self, dia: str, professor: str) -> tuple:
        """Retorna (primera_hora, ultima_hora) amb activitat real del professor al dia donat.
        Només compta hores amb assignatura no buida (ignora forats).
        Retorna (None, None) si no treballa aquell dia."""
        dia_data = self.horari.get(dia, {})
        primera = None
        ultima = None
        for hora in self.hores:
            activitat = dia_data.get(hora, {}).get(professor)
            if activitat and activitat.get("assignatura", ""):
                if primera is None:
                    primera = hora
                ultima = hora
        return (primera, ultima)

    def get_all_subjects(self) -> set[str]:
        """
        Retorna totes les assignatures úniques del XML
        Exclou '-' i valors buits
        NOTA: Només inclou assignatures de professors fins al límit configurat
              (self.horari ja està filtrat durant carregar())
        """
        assignatures = set()
        for dia_hores in self.horari.values():
            for hora_profs in dia_hores.values():
                for dades in hora_profs.values():
                    assignatura = dades.get("assignatura", "")
                    if assignatura:  # Només assignatures reals (no buides)
                        assignatures.add(assignatura)
        return assignatures
