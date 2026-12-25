"""
Lògica principal de substitucions
"""

import logging
import random
from collections import defaultdict
from collections.abc import Collection, Mapping, Set
from fractions import Fraction

from config import constants
from grups.disponibilitat import sense_classe
from i18n_setup import translate as _
from prioritats.memoria import categoria_de_prioritat
from substitucions.encadenades import activitat_encadenada, cal_encadenada
from substitucions.files import FilaSubstitucio, PropostaSubstitucio, clau_fila
from substitucions.quota import SaldoQuota, repartiment

log = logging.getLogger(__name__)


def absents_a_hora(absents: dict[str, list[str]], hora: str) -> set[str]:
    """Qui és absent a aquella hora (l'absència compta per hores, no tot el dia)."""
    return {professor for professor, hores in absents.items() if hora in hores}


def candidats_per_categoria(
    disponibles: list[tuple[str, str, str]], exclosos: Set[str] = frozenset()
) -> dict[int, list[tuple[str, str, str]]]:
    """Regla única de candidats: els disponibles agrupats per categoria de Prioritats.

    Fora els `exclosos` i els tipus que no tenen cap categoria. La fan servir
    el motor, la millora final de «Reassigna» i el vigilant absent.
    """
    per_categoria = defaultdict(list)
    for professor, tipus, detall in disponibles:
        if professor in exclosos:
            continue
        categoria = categoria_de_prioritat(tipus)
        if categoria < len(constants.ORDRE_PRIORITATS):
            per_categoria[categoria].append((professor, tipus, detall))
    return per_categoria


def pes_valid(pes: int | None) -> int:
    """Un pes de Prioritats tal com compta: sense pes, nul, zero o negatiu, 1."""
    return pes if pes is not None and pes > 0 else 1


def pes_de(tipus: str) -> int:
    """Pes de Prioritats per a la quota i el sorteig (sense pes configurat, p. ex.
    alliberats: 1)."""
    return pes_valid(constants.PRIORITATS.get(tipus))


def candidats_per_prioritat(
    candidats_per_categoria: dict[int, list],
    categories_actives,
    professors_exclosos: Set[str] = frozenset(),
) -> list[list[tuple[str, str, str]]]:
    """Els candidats de cada categoria activa amb disponibles, de més a menys
    prioritat.

    No desempata: conserva l'ordre d'entrada perquè l'atzar el resolgui en un
    pas separat.
    """
    per_prioritat = []
    for categoria in sorted(candidats_per_categoria):
        if categoria < len(categories_actives) and not categories_actives[categoria]:
            continue
        candidats = [
            candidat for candidat in candidats_per_categoria[categoria] if candidat[0] not in professors_exclosos
        ]
        if candidats:
            per_prioritat.append(candidats)
    return per_prioritat


def candidats_de_maxima_prioritat(
    candidats_per_categoria: dict[int, list],
    categories_actives,
    professors_exclosos: Set[str] = frozenset(),
) -> list[tuple[str, str, str]]:
    """Els candidats de la primera categoria activa amb disponibles."""
    per_prioritat = candidats_per_prioritat(candidats_per_categoria, categories_actives, professors_exclosos)
    return per_prioritat[0] if per_prioritat else []


def text_tipus_substitut(tipus: str, detall: str) -> str:
    """El text que es desa a la fila per a un substitut de `tipus` (invers de `tipus_real`).

    Evita la duplicació: si tipus == detall i no és «alliberat», «disponible (tipus)».
    Els alliberats mai tenen tipus == detall (el detall sempre és «tenia X - Y»).
    """
    if tipus == detall and tipus != "alliberat":
        return f"disponible ({tipus})"
    return f"{tipus} ({detall})"


def tipus_real(tipus_substitut: str) -> str:
    """Tipus de Prioritats a partir del text guardat a la substitució."""
    if tipus_substitut.startswith("disponible (") and tipus_substitut.endswith(")"):
        return tipus_substitut[12:-1]
    if tipus_substitut.startswith("alliberat"):
        return "alliberat"
    return tipus_substitut.split(" (", 1)[0]


def escull_candidats_amb_quota(
    candidats: list[tuple[str, str, str]], quota: SaldoQuota, hora: str, k: int, rng=random
) -> list[tuple[str, str, str]]:
    """Els k de saldo més alt després d'apuntar la part d'avui (repartiment de
    les k substitucions de l'hora entre aquests candidats segons el pes; amb
    k ≥ candidats, tots). Desempats: qui fa més temps que no ha cobert la
    franja (mai, primer), el saldo global més alt i, al final, l'atzar ponderat
    pel pes, sense repetir. Sense atzar, l'ordre d'entrada és estable."""
    if k <= 0 or not candidats:
        return []
    avui = repartiment([pes_de(tipus) for _, tipus, _ in candidats], k)

    def ordre(index: int) -> tuple[Fraction, int, Fraction]:
        professor, tipus, _ = candidats[index]
        clau = quota.clau(hora, tipus, professor)
        ultima = quota.ultima.get(clau)
        return (
            quota.saldo(clau) + avui[index],
            -ultima.toordinal() if ultima else 0,
            quota.globals.get(professor, Fraction(0)),
        )

    ordres = [ordre(i) for i in range(len(candidats))]
    triats: list[tuple[str, str, str]] = []
    for valor in sorted(set(ordres), reverse=True):
        empatats = [c for c, o in zip(candidats, ordres, strict=True) if o == valor]
        triats += _sorteja(empatats, k - len(triats), rng)
        if len(triats) == k:
            break
    return triats


def _sorteja(empatats: list[tuple[str, str, str]], n: int, rng) -> list[tuple[str, str, str]]:
    """n dels empatats a l'atzar ponderat pel pes, sense repetir (tots, si n'hi
    ha prou; sense atzar, els primers)."""
    if len(empatats) <= n:
        return empatats
    if rng is None:
        return empatats[:n]
    restants = list(empatats)
    triats: list[tuple[str, str, str]] = []
    while len(triats) < n:
        triat = rng.choices(restants, weights=[pes_de(tipus) for _, tipus, _ in restants], k=1)[0]
        restants.remove(triat)
        triats.append(triat)
    return triats


def escull_candidat_amb_quota(
    candidats: list[tuple[str, str, str]], quota: SaldoQuota, hora: str, rng=random
) -> tuple[str, str, str] | None:
    """Una sola substitució (`escull_candidats_amb_quota` amb k = 1)."""
    triats = escull_candidats_amb_quota(candidats, quota, hora, 1, rng)
    return triats[0] if triats else None


class CandidateValidator:
    """Validador centralitzat per candidats a substitucions"""

    def __init__(self, rng=None, quota: SaldoQuota | None = None):
        self.rng = random if rng is None else rng
        self.quota = quota if quota is not None else SaldoQuota()

    def tria(
        self, candidats_per_categoria: dict[int, list], exclosos: Set[str], hora: str, k: int
    ) -> list[tuple[str, str, str]]:
        """Els substituts de k substitucions de la mateixa hora, triats alhora:
        primer s'omple la categoria activa de més prioritat (quota entre els
        seus candidats) i el que no hi cap passa a la següent."""
        triats: list[tuple[str, str, str]] = []
        for candidats in candidats_per_prioritat(candidats_per_categoria, constants.CATEGORIES_ACTIVES, exclosos):
            if len(triats) == k:
                break
            triats += escull_candidats_amb_quota(candidats, self.quota, hora, k - len(triats), self.rng)
        return triats


class GestorSubstitucions:
    """Gestiona l'assignació de substitucions"""

    def __init__(self, gestor_horari, gestor_alliberats, gestor_absencies, *, no_substituir: frozenset[str]):
        """`no_substituir`: la llista vigent el dia que s'assigna
        (substitucions.context.get_gestors)."""
        self.horari = gestor_horari
        self.no_substituir = no_substituir
        self.alliberats = gestor_alliberats
        self.absencies = gestor_absencies
        self.validator: CandidateValidator | None = None  # el crea assignar_substitucions
        # Estat d'una assignació: el fixa assignar_substitucions (o qui cridi
        # _generar_substitucions_vigilants). Buit fins llavors.
        self.professors_ocupats_examens: Mapping[str, Collection[str]] = {}
        # Qui no pot substituir per hora però no vigila (els substituts de les
        # files de vigilant absent): no se'ls cobreix la classe
        self.altres_ocupats: Mapping[str, Collection[str]] = {}
        self.grups_sense_classe_dict: dict[str, set[str]] = {}
        self.substitucions_existents: dict[str, FilaSubstitucio] = {}
        self.omplir = True  # False: no es tria cap substitut nou
        # Avisos per a la pantalla: {codi, params}; el text, en l'idioma de la pantalla
        self.avisos: list[dict] = []

    def assignar_substitucions(
        self,
        dia: str,
        absents: dict[str, list[str]],
        grups_sense_classe: dict[str, set[str]],
        professors_ocupats_examens: Mapping[str, Collection[str]] | None = None,
        substitucions_existents: dict[str, FilaSubstitucio] | None = None,
        absents_tipus: dict[tuple[str, str], str] | None = None,
        omplir: bool = True,
        rng=None,
        quota: SaldoQuota | None = None,
        altres_ocupats: Mapping[str, Collection[str]] | None = None,
    ) -> list[PropostaSubstitucio]:
        """Assigna substituts automàticament per hores

        Args:
            grups_sense_classe: els grups sense classe de cada hora ({hora: grups})
            professors_ocupats_examens: els vigilants de cada hora (no substitueixen i
                se'ls cobreix la classe que deixen)
            altres_ocupats: qui no pot substituir però no vigila (p. ex. els substituts
                de les files de vigilant absent): només s'exclouen de la tria
            omplir: si és False, només es conserven els substituts que ja hi havia i les
                files noves queden pendents (es fa servir després d'un canvi del dia:
                no s'assigna ningú sense que l'usuari ho demani)
        """
        self.omplir = omplir
        self.avisos = []

        logger = logging.getLogger(__name__)
        logger.debug(
            f"🔵 assignar_substitucions() START: dia='{dia}', absents={len(absents)}, horari={bool(self.horari)}"
        )

        # Guarda info dels professors ocupats i substitucions existents
        self.professors_ocupats_examens = professors_ocupats_examens or {}
        self.altres_ocupats = altres_ocupats or {}
        self.substitucions_existents = substitucions_existents or {}

        self.grups_sense_classe_dict = grups_sense_classe

        self.validator = CandidateValidator(rng=rng, quota=quota)

        substitucions = self.absencies.get_substitucions_necessaries(dia, absents, absents_tipus)
        logger.debug(_("   📋 get_substitucions_necessaries retorna {} substitucions").format(len(substitucions)))

        substitucions = self._filtra_necessitats_del_dia(substitucions)

        # Afegeix substitucions per vigilants amb classe
        substitucions_vigilants = self._generar_substitucions_vigilants(dia, absents)

        # Afegeix les noves substitucions a la llista
        substitucions.extend(substitucions_vigilants)

        # Agrupa substitucions per hora
        substitucions_per_hora = defaultdict(list)
        for sub in substitucions:
            if not sub.separador:
                hora = sub.hora
                substitucions_per_hora[hora].append(sub)

        # Processa cada hora per separat (amb grups específics per hora)
        totes_substitucions_encadenades = []
        for hora, subs_hora in substitucions_per_hora.items():
            grups_hora = self.grups_sense_classe_dict.get(hora, set())
            subs_encadenades = self._assignar_substitucions_per_hora(dia, hora, subs_hora, grups_hora, absents)
            if subs_encadenades:
                totes_substitucions_encadenades.extend(subs_encadenades)

        # Afegeix totes les substitucions encadenades a la llista principal
        substitucions.extend(totes_substitucions_encadenades)

        self._recupera_encadenades_desades(substitucions)

        logger.debug(_("🔵 assignar_substitucions() END: retorna {} substitucions").format(len(substitucions)))
        return substitucions

    def _filtra_necessitats_del_dia(self, substitucions: list[PropostaSubstitucio]) -> list[PropostaSubstitucio]:
        substitucions_filtrades = []
        for sub in substitucions:
            if sub.separador:
                continue
            hora = sub.hora
            grup = sub.grup
            assignatura = sub.assignatura
            grups_hora = self.grups_sense_classe_dict.get(hora, set())
            professor = sub.professor_absent or sub.professor
            if self.horari.grup_amagat(grup):
                continue  # la classe d'un grup amagat queda fora del gestor

            # Afegir si:
            # 1. Té grup vàlid i no queda sense classe (grup o professor alliberat), O
            # 2. No té grup però l'assignatura necessita substitució (VP, GP, etc.)
            if (grup and not sense_classe(professor, grup, grups_hora)) or (
                not grup and assignatura not in self.no_substituir and not sense_classe(professor, "", grups_hora)
            ):
                substitucions_filtrades.append(sub)

        # Recomponem la llista: separadors + substitucions filtrades
        return [sub for sub in substitucions if sub.separador or sub in substitucions_filtrades]

    def _recupera_encadenades_desades(self, substitucions: list[PropostaSubstitucio]) -> None:
        # Recupera les encadenades desades que no s'han regenerat
        if self.substitucions_existents:
            claus_existents = set()
            substituts_actius: dict[str, set[str]] = {}  # {hora: {substitut1, substitut2, ...}}

            for sub in substitucions:
                if not sub.separador:
                    clau = clau_fila(sub.professor_absent, sub.hora, sub.assignatura, sub.grup)
                    claus_existents.add(clau)

                    # Registra substituts actius per hora (per validar encadenades)
                    if sub.substitut:
                        hora = sub.hora
                        if hora not in substituts_actius:
                            substituts_actius[hora] = set()
                        substituts_actius[hora].add(sub.substitut)

            encadenades_preservades = 0
            encadenades_descartades = 0
            for clau, dades in self.substitucions_existents.items():
                if dades.tipus_absencia == "ENCADENADA" and clau not in claus_existents:
                    # Reconstrueix la substitució encadenada
                    parts = clau.split("|")
                    if len(parts) == 4:
                        professor_absent = parts[0]
                        hora = parts[1]

                        # Només preserva si el professor_absent és un substitut actiu a aquesta hora
                        # i l'activitat encara en fa una (la regla única de les encadenades)
                        if (
                            hora in substituts_actius
                            and professor_absent in substituts_actius[hora]
                            and cal_encadenada(parts[2], self.no_substituir)
                        ):
                            encadenada_preservada = PropostaSubstitucio(
                                professor_absent=professor_absent,
                                hora=hora,
                                assignatura=parts[2],
                                grup=parts[3],
                                tipus_absencia="ENCADENADA",
                                substitut=dades.substitut or "",
                                tipus_substitut=dades.tipus_substitut or "",
                                comentaris=dades.comentaris or "",
                            )
                            substitucions.append(encadenada_preservada)
                            encadenades_preservades += 1
                        else:
                            encadenades_descartades += 1

            if encadenades_preservades > 0:
                log.debug(f"  🔗 {encadenades_preservades} encadenades preservades del JSON")
            if encadenades_descartades > 0:
                log.debug(f"  🗑️ {encadenades_descartades} encadenades descartades (substitució mare no existeix)")

    def _generar_substitucions_vigilants(
        self, dia: str, absents: dict[str, list[str]] | None = None
    ) -> list[PropostaSubstitucio]:
        """Les cobertures dels vigilants per a «Genera pendents» i «Regenera tot»:
        si el càlcul falla, es registra, s'avisa i la resta de la generació continua."""
        try:
            return self.cobertures_de_vigilants(dia, absents)
        except Exception:
            log.warning("No s'han pogut generar les substitucions dels vigilants", exc_info=True)
            self.avisos.append({"codi": "cobertures_vigilants_fallides", "params": {}})
            return []

    def cobertures_de_vigilants(
        self, dia: str, absents: dict[str, list[str]] | None = None
    ) -> list[PropostaSubstitucio]:
        """Genera substitucions per professors que fan vigilància però tenen classe assignada.

        `absents` ({professor: [hores]}): si el vigilant és absent a aquella hora,
        no se'n genera cap: la seva classe ja la cobreix la seva ABSENCIA (i
        l'examen, la VIGILANCIA_ABSENT). Si no, la classe quedaria coberta dues
        vegades."""
        substitucions_vigilants: list[PropostaSubstitucio] = []
        absents = absents or {}

        if not self.professors_ocupats_examens:
            return substitucions_vigilants

        for hora, vigilants in self.professors_ocupats_examens.items():
            for vigilant in vigilants:
                if hora in absents.get(vigilant, ()):
                    continue
                # Comprova si aquest vigilant té classe assignada a aquesta hora
                activitat = self.horari.get_activitat(dia, hora, vigilant)

                if not activitat:
                    continue
                grup = activitat.get("grup", "")
                assignatura = activitat.get("assignatura", "")
                # Una classe amb grup (no amagat) o, sense grup, una activitat de
                # Prioritats que no és a «No substituir»; mai si està alliberat
                if (
                    assignatura
                    and (not self.horari.grup_amagat(grup) if grup else cal_encadenada(assignatura, self.no_substituir))
                    and not sense_classe(vigilant, grup, self.grups_sense_classe_dict.get(hora, ()))
                ):
                    substitucions_vigilants.append(
                        PropostaSubstitucio(
                            professor=vigilant,
                            professor_absent=vigilant,
                            hora=hora,
                            assignatura=assignatura,
                            grup=grup,
                            aula=activitat.get("aula", ""),
                            substitut="",  # S'assignarà després
                            tipus_substitut="",
                            comentaris="",
                            tipus_absencia="VIGILANCIA",  # Marca especial per identificar-la
                        )
                    )

        return substitucions_vigilants

    def _assignar_substitucions_per_hora(
        self,
        dia: str,
        hora: str,
        substitucions: list[PropostaSubstitucio],
        grups_sense_classe: set[str],
        absents: dict[str, list[str]],
    ) -> list[PropostaSubstitucio]:
        """Assigna substitucions per una hora específica amb estratègia CONSERVADORA

        Returns:
            List[Dict]: Llista de substitucions encadenades generades
        """

        logger = logging.getLogger(__name__)
        logger.debug(
            _("   🟡 _assignar_substitucions_per_hora(): dia='{}', hora='{}', {} subs").format(
                dia, hora, len(substitucions)
            )
        )

        candidats_per_categoria, ocupats_hora = self._seleccio_candidats_per_hora(
            dia, hora, grups_sense_classe, absents
        )

        logger.debug(
            _("      📊 {} candidats trobats per hora {}").format(sum(map(len, candidats_per_categoria.values())), hora)
        )

        self._aplica_assignacions(substitucions, hora, candidats_per_categoria, ocupats_hora)

        # SUBSTITUCIONS ENCADENADES: Genera substitucions per disponibles que ara fan substitució
        substitucions_encadenades = []
        for sub in substitucions:
            activitat = activitat_encadenada(sub.tipus_substitut, self.no_substituir) if sub.substitut else None
            if activitat:
                substitucions_encadenades.append(
                    PropostaSubstitucio(
                        professor_absent=sub.substitut,
                        hora=hora,
                        assignatura=activitat,
                        grup="",
                        tipus_absencia="ENCADENADA",
                    )
                )

        # Processa substitucions encadenades (només 1 nivell de profunditat): una
        # tria nova entre els que encara són lliures
        self._aplica_assignacions(substitucions_encadenades, hora, candidats_per_categoria, ocupats_hora)

        if substitucions_encadenades:
            log.debug(f"  🔗 Generades {len(substitucions_encadenades)} substitucions encadenades a {hora}")

        return substitucions_encadenades

    def _seleccio_candidats_per_hora(
        self, dia: str, hora: str, grups_sense_classe: set[str], absents: dict[str, list[str]]
    ) -> tuple[dict[int, list], set[str]]:
        """Prepara i filtra candidats per una hora específica"""
        disponibles = self.alliberats.get_tots_disponibles(dia, hora, grups_sense_classe)
        # Ocupats d'entrada: els substituts de les files que es conserven a
        # aquesta hora (totes les desades amb substitut, també les que el
        # motor no retroba per clau o les encadenades que es processen
        # després). Si no, se'ls podia triar per a una altra fila de l'hora.
        reservats = {
            fila.substitut
            for fila in self.substitucions_existents.values()
            if fila.substitut and (fila.hora or "").strip() == hora
        }
        # Fora els absents (els que tenen una absència coberta ja no són a l'horari del dia)
        return candidats_per_categoria(disponibles, absents_a_hora(absents, hora)), reservats

    def _aplica_assignacions(
        self,
        substitucions: list[PropostaSubstitucio],
        hora: str,
        candidats_per_categoria: dict[int, list],
        ocupats_hora: set[str],
    ) -> None:
        """Conserva les files que ja existien i tria alhora els substituts de les
        noves (repartiment conjunt de l'hora; amb menys candidats que files,
        s'omplen en l'ordre de l'XML)."""
        noves = [sub for sub in substitucions if not self._conserva(sub, hora, ocupats_hora)]
        if not self.omplir:
            return
        # Una fila amagada per «No substituir» (p. ex. la cobertura de la classe
        # d'un vigilant amb una activitat de la llista) queda sense substitut:
        # no se li tria ningú ni compta a la quota
        noves = [sub for sub in noves if sub.assignatura not in self.no_substituir]
        triats = self._escollir_candidats(candidats_per_categoria, ocupats_hora, hora, len(noves))
        for sub, (prof, tipus, detall) in zip(noves, triats, strict=False):
            sub.substitut = prof
            sub.tipus_substitut = text_tipus_substitut(tipus, detall)
            ocupats_hora.add(prof)

    def _conserva(self, sub: PropostaSubstitucio, hora: str, ocupats_hora: set[str]) -> bool:
        """Una fila que ja existia es conserva tal com és, amb substitut o sense.

        «Genera pendents» no reescriu les files que ja tenen substitut: si aquí se'n
        triés un altre, no es desaria i en canvi ocuparia aquell professor per a les
        pendents de la mateixa hora. Si un substitut desat ja no és vàlid, ho detecten
        les validacions del PDF i «Reassignar problemàtics», que el treu."""
        # Clau semàntica (sense tipus_absencia per preservar substituts en canvis SERVEI ↔ ABSENCIA)
        sub_anterior = self.substitucions_existents.get(
            clau_fila(sub.professor_absent, hora, sub.assignatura, sub.grup)
        )
        if sub_anterior is None:
            return False
        substitut_actual = sub_anterior.substitut or ""
        sub.substitut = substitut_actual
        sub.tipus_substitut = (sub_anterior.tipus_substitut or "") if substitut_actual else ""
        sub.comentaris = sub_anterior.comentaris or ""
        # Respecta el tipus de la proposta nova (absència, servei, vigilància).
        if substitut_actual:
            ocupats_hora.add(substitut_actual)
        return True

    def _escollir_candidats(
        self, candidats_per_categoria: dict[int, list], ocupats_hora: set[str], hora_actual: str, k: int
    ) -> list[tuple[str, str, str]]:
        """Els substituts de k files noves de l'hora, fora qui ja substitueix,
        vigila o no pot substituir."""
        exclosos = set(ocupats_hora)
        exclosos |= set(self.professors_ocupats_examens.get(hora_actual, ()))
        exclosos |= set(self.altres_ocupats.get(hora_actual, ()))
        assert self.validator is not None  # només s'hi arriba des d'assignar_substitucions
        return self.validator.tria(candidats_per_categoria, exclosos, hora_actual, k)
