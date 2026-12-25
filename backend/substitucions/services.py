"""Casos d'ús de les substitucions d'un dia, sense dependències HTTP."""

import random
from datetime import date

from sqlalchemy.orm import Session

from absencia_coberta.domain import absencia_coberta_de, missatge_absencia_coberta
from database import inicia_escriptura
from errors_domini import Conflicte, NoTrobat, NoValid
from grups.lectures import AlliberatsDelDia
from horari.domain import Dia
from i18n_setup import translate as _
from prioritats.repositories import NoSubstituirRepository
from substitucions.absencies import desa_absencies
from substitucions.assignacio import text_tipus_substitut
from substitucions.domain import DiaEscolar
from substitucions.encadenades import reconcilia_encadenades
from substitucions.files import FilaSubstitucio
from substitucions.generacio import genera_substitucions_dia
from substitucions.prioritat import MillorsSubstituts
from substitucions.quota import carrega_quota
from substitucions.reconciliacio import desa_candidats_quota, treu_substituts_no_valids
from substitucions.repositories import SubstitucioRepository
from substitucions.vigilancia_absent import es_vigilancia_absent


class ConflicteSubstitucions(Conflicte):
    """Conflicte optimista que inclou la versió actual per a la pantalla."""

    def __init__(self, current_data: FilaSubstitucio | list[FilaSubstitucio]):
        super().__init__(
            "Aquest registre ha estat modificat per un altre usuari",
            codi="substitucio_modificada",
        )
        self.current_data = current_data


def _atzar():
    """Atzar dels empats de quota; els tests poden injectar-hi un generador.
    És el `random` global, i no un Random propi com vigilancies.services._atzar,
    a propòsit: l'arnès de substitucions en fixa la llavor (random.seed) per
    obtenir sempre el mateix resultat. No s'han d'unificar."""
    return random


def genera_substitucions(
    db: Session,
    dia: Dia,
    *,
    regenerar_tot: bool,
    omplir: bool,
) -> dict:
    resultat = genera_substitucions_dia(db, dia, regenerar_tot, omplir, rng=_atzar())
    db.commit()
    return resultat


def actualitza_absencies(db: Session, dia: Dia, professor: str, update) -> dict:
    data = dia.data
    _, horari, _, absencies = dia.gestors()
    substitucions_list = SubstitucioRepository.get_by_date(db, data)

    if not update.force and update.updated_at_map is None:
        raise NoValid(
            "Falta el camp updated_at_map per comprovar conflictes",
            codi="falta_updated_at_map",
        )

    comprova_versions = bool(not update.force and update.updated_at_map)
    if comprova_versions:
        _comprova_versions_llegides(_files_editables(substitucions_list, professor), update.updated_at_map)

    if (update.hores_absencia or update.hores_servei) and (baixa := absencia_coberta_de(db, professor, data)):
        raise NoValid(
            missatge_absencia_coberta(professor, baixa),
            codi="professor_amb_absencia_coberta",
        )

    if comprova_versions:
        _reserva_versions(db, data, professor, _files_editables(substitucions_list, professor), update.updated_at_map)

    resultat = desa_absencies(
        db,
        data,
        professor,
        update.hores_absencia,
        update.hores_servei,
        gestors=(horari, absencies),
    )
    db.commit()
    return {
        "success": True,
        **resultat,
    }


def _files_editables(files: list[FilaSubstitucio], professor: str) -> list[FilaSubstitucio]:
    """Les files del professor que la pantalla d'absències ha llegit (no les de vigilant absent)."""
    return [sub for sub in files if sub.professor_absent == professor and not es_vigilancia_absent(sub)]


def _comprova_versions_llegides(files: list[FilaSubstitucio], updated_at_map: dict) -> None:
    """Conflicte amb les files que ja tenen una altra versió que la llegida."""
    conflictes = [
        sub
        for sub in files
        if (llegida := updated_at_map.get(sub.hora)) and sub.updated_at and llegida != sub.updated_at
    ]
    if conflictes:
        raise ConflicteSubstitucions(conflictes)


def _reserva_versions(db: Session, data: date, professor: str, files: list[FilaSubstitucio], updated_at_map: dict):
    """Els UPDATE sense canvi comproven les versions i retenen el bloqueig
    d'escriptura fins al commit de tota l'operació d'absències. Si una ha
    canviat entretant, el conflicte porta totes les files actuals del professor."""
    for sub in files:
        esperat = updated_at_map.get(sub.hora)
        if esperat and SubstitucioRepository.update(db, int(sub.id), {}, updated_at_esperat=esperat) is None:
            db.rollback()
            actuals = [s for s in SubstitucioRepository.get_by_date(db, data) if s.professor_absent == professor]
            raise ConflicteSubstitucions(actuals)


# Després de la vigilància i del substitut repetit, l'ordre dels errors de la
# tria manual (motius_substitut els dona en un altre ordre: baixa abans que absent)
PRECEDENCIA_MANUAL = ("absent", "baixa", "fora_horari", "classe")


def _rebutja_motius_manual(motius: list, substitut: str, hora: str) -> None:
    """Tradueix els motius comuns als codis de la tria manual. La pantalla en
    mostra el text pel codi (errors.<codi>, el mateix en català: test_codis_errors);
    el d'aquí, amb gettext, és el de reserva."""
    for motiu in motius:
        match motiu["motiu"]:
            case "fora_horari":
                raise NoValid(
                    _("{substitut} no és un professor de l’horari d’aquell dia").format(substitut=substitut),
                    codi="substitut_fora_horari",
                    params={"substitut": substitut},
                )
            case "vigilancia":
                raise NoValid(
                    _("{substitut} ja està assignat com a VIGILANT a les {hora}").format(
                        substitut=substitut, hora=hora
                    ),
                    codi="substitut_vigilant",
                    params={"substitut": substitut, "hora": hora},
                )
            case "absent":
                raise NoValid(
                    _("{substitut} està ABSENT a les {hora}!").format(substitut=substitut, hora=hora),
                    codi="substitut_absent",
                    params={"substitut": substitut, "hora": hora},
                )
            case "baixa":
                raise NoValid(
                    _("{substitut} té una ABSÈNCIA COBERTA aquell dia!").format(substitut=substitut),
                    codi="substitut_amb_absencia_coberta",
                    params={"substitut": substitut},
                )
            case "classe":
                raise NoValid(
                    _("{substitut} té CLASSE a les {hora} ({assignatura}, {grup})").format(
                        substitut=substitut,
                        hora=hora,
                        assignatura=motiu["classe_assignatura"],
                        grup=motiu["classe_grup"],
                    ),
                    codi="substitut_amb_classe",
                    params={
                        "substitut": substitut,
                        "hora": hora,
                        "assignatura": motiu["classe_assignatura"],
                        "grup": motiu["classe_grup"],
                    },
                )


def actualitza_substitut(db: Session, dia: Dia, hora: str, professor: str, update) -> dict:
    """Assigna un substitut a mà en una sola transacció (regles 1–26)."""
    data = dia.data
    inicia_escriptura(db)
    files = SubstitucioRepository.get_by_date(db, data)
    fila = _troba_fila(files, update, data, hora, professor)
    _comprova_versio(fila, update)
    files_a_alliberar = _valida_substitut(db, dia, fila, update, files)
    fila_desada, alliberades = _aplica(db, dia, fila, update, files_a_alliberar)
    encadenades = reconcilia_encadenades(db, data)  # regles 24–25
    db.commit()
    return {
        "success": True,
        "updated_at": fila_desada.updated_at.isoformat() if fila_desada and fila_desada.updated_at else None,
        "alliberades": alliberades,
        "encadenades": encadenades,
    }


def _troba_fila(files: list[FilaSubstitucio], update, data: date, hora: str, professor: str) -> FilaSubstitucio:
    """Tria la fila per identificador o per hora, professor i versió (regles 1–5)."""
    if update.id is not None:
        fila = next((sub for sub in files if sub.id == update.id), None)
        if fila is None:
            data_iso = data.isoformat()
            raise NoTrobat(
                f"No s'ha trobat la substitució amb identificador {update.id} per al dia {data_iso}",
                codi="substitucio_id_no_trobat",
                params={"id": update.id, "data": data_iso},
            )
        if fila.hora != hora or fila.professor_absent != professor:
            raise NoValid(
                "La substitució indicada no correspon a la data, l'hora i el professor de la URL",
                codi="substitucio_id_no_concorda",
            )
        return fila

    coincidencies = [fila for fila in files if fila.hora == hora and fila.professor_absent == professor]
    if coincidencies:
        versio = update.updated_at
        return next((fila for fila in coincidencies if versio and fila.updated_at == versio), coincidencies[0])
    raise NoTrobat(
        f"Substitució no trobada: {hora} - {professor}",
        codi="substitucio_no_trobada",
        params={"hora": hora, "professor": professor},
    )


def _comprova_versio(fila: FilaSubstitucio, update) -> None:
    """Comprova la versió llegida, llevat que es forci el canvi (regles 6–8)."""
    if not update.force:
        if not update.updated_at:
            raise NoValid("Falta el camp updated_at per comprovar conflictes", codi="falta_updated_at")
        if fila.updated_at and update.updated_at != fila.updated_at:
            raise ConflicteSubstitucions(fila)


def _valida_substitut(
    db: Session, dia: Dia, fila: FilaSubstitucio, update, files: list[FilaSubstitucio]
) -> list[FilaSubstitucio]:
    """Valida la tria en ordre i recull les files a alliberar (regles 10–18 i 20)."""
    substitut_normalitzat = update.substitut or ""  # NomNet: ja arriba net
    if not substitut_normalitzat:
        return []
    hora = fila.hora
    assignatura_actual = fila.assignatura
    if assignatura_actual in NoSubstituirRepository.vigents_a(db, dia.data):
        raise NoValid(
            _(
                "No es pot assignar substitut: '{assignatura}' està a la llista d'activitats que NO es substitueixen"
            ).format(assignatura=assignatura_actual),
            codi="activitat_no_substituible",
            params={"assignatura": assignatura_actual},
        )

    estat = DiaEscolar(db, dia, estricte=True)
    # Tots els motius d'una vegada; es rebutgen en l'ordre de la tria manual:
    # vigilància, després el substitut repetit i després la resta
    motius = {m["motiu"]: m for m in estat.motius_substitut(substitut_normalitzat, hora)}
    _rebutja_motius_manual([motius[m] for m in ("vigilancia",) if m in motius], substitut_normalitzat, hora)

    files_a_alliberar = []
    for sub in files:
        if sub.hora != hora or sub.substitut != substitut_normalitzat or sub.professor_absent == fila.professor_absent:
            continue
        if not update.moure:
            raise NoValid(
                _(
                    "{substitut} ja està assignat com a SUBSTITUT per {absent} ({assignatura}, {grup}) a les {hora}"
                ).format(
                    substitut=substitut_normalitzat,
                    absent=sub.professor_absent,
                    assignatura=sub.assignatura,
                    grup=sub.grup,
                    hora=hora,
                ),
                codi="substitut_repetit",
                params={
                    "substitut": substitut_normalitzat,
                    "absent": sub.professor_absent,
                    "assignatura": sub.assignatura,
                    "grup": sub.grup,
                    "hora": hora,
                },
            )
        files_a_alliberar.append(sub)

    _rebutja_motius_manual([motius[m] for m in PRECEDENCIA_MANUAL if m in motius], substitut_normalitzat, hora)
    return files_a_alliberar


def _aplica(db: Session, dia: Dia, fila: FilaSubstitucio, update, files_a_alliberar: list[FilaSubstitucio]):
    """Aplica els canvis i desfà l'operació si la versió ha canviat (regles 8–9 i 19–23)."""
    hora = fila.hora
    alliberades = []
    for altra in files_a_alliberar:
        SubstitucioRepository.update(db, int(altra.id), {"substitut": "", "tipus_substitut": ""})
        alliberades.append({k: getattr(altra, k) for k in ("hora", "professor_absent", "assignatura", "grup")})

    canvis: dict[str, str] = {}
    if update.substitut is not None:
        tipus = _tipus_manual(db, dia, hora, update.substitut) if update.substitut else ""
        canvis.update(substitut=update.substitut, tipus_substitut=tipus)

    if update.comentaris is not None:
        canvis["comentaris"] = update.comentaris

    versio_esperada = None if update.force else update.updated_at
    fila_desada = SubstitucioRepository.update(db, int(fila.id), canvis, updated_at_esperat=versio_esperada)
    if fila_desada is None and not update.force:
        db.rollback()
        actual = next((sub for sub in SubstitucioRepository.get_by_date(db, dia.data) if sub.id == fila.id), fila)
        raise ConflicteSubstitucions(actual)
    if update.substitut is not None:
        desa_candidats_quota(db, dia, [hora])  # també una tria a mà compta per a la quota
    return fila_desada, alliberades


def _tipus_manual(db: Session, dia: Dia, hora: str, substitut: str) -> str:
    """El tipus del substitut triat a mà segons els disponibles de l'hora; buit si no hi és (regla 21)."""
    _, horari, alliberats, _ = dia.gestors()
    dia_name = horari.get_dia_name(dia.data.weekday())
    grups_hora = set(AlliberatsDelDia.get_by_date(db, dia.data).get(hora, []))
    tipus_map = {
        prof: (tipus, detall) for prof, tipus, detall in alliberats.get_tots_disponibles(dia_name, hora, grups_hora)
    }
    tipus, detall = tipus_map.get(substitut, ("", ""))
    return text_tipus_substitut(tipus, detall) if tipus else ""


def reassigna_problematiques(db: Session, dia: Dia) -> dict:
    data = dia.data
    substitucions_data = SubstitucioRepository.get_by_date(db, data)
    if not substitucions_data:
        data_iso = data.isoformat()
        raise NoTrobat(
            f"No hi ha substitucions per {data_iso}", codi="dia_sense_substitucions", params={"data": data_iso}
        )

    substituts_abans = {str(sub.id): sub.substitut or "" for sub in substitucions_data if sub.id}
    cleared = len(treu_substituts_no_valids(db, data))
    rng = _atzar()
    quota = carrega_quota(db, data)
    resultat_generacio = genera_substitucions_dia(
        db,
        dia,
        regenerar_tot=False,
        rng=rng,
        quota=quota,
    )
    avisos = list(resultat_generacio.get("avisos", []))
    substitucions_despres = SubstitucioRepository.get_by_date(db, data)

    millors = MillorsSubstituts(DiaEscolar(db, dia), dia.gestors(), rng=rng, quota=quota)
    for sub in substitucions_despres:
        millor = millors.millor(sub)
        if millor and sub.id:
            professor, tipus, detall, _ = millor
            SubstitucioRepository.update(
                db,
                int(sub.id),
                {
                    "substitut": professor,
                    "tipus_substitut": text_tipus_substitut(tipus, detall) if tipus else "",
                },
            )
            millors.canvia(sub.hora, sub.substitut or "", professor)
    desa_candidats_quota(db, dia)
    reconcilia_encadenades(db, data)
    substitucions_despres = SubstitucioRepository.get_by_date(db, data)

    canvis = []
    for sub in substitucions_despres:
        sub_id = str(sub.id) if sub.id else ""
        if not sub_id:
            continue
        abans = substituts_abans.get(sub_id, "")
        despres = sub.substitut or ""
        if abans != despres and (abans or despres):
            canvis.append(
                {
                    "hora": sub.hora,
                    "professor_absent": sub.professor_absent,
                    "assignatura": sub.assignatura,
                    "grup": sub.grup,
                    "abans": abans,
                    "despres": despres,
                }
            )

    db.commit()
    return {
        "success": True,
        "cleared": cleared,
        "changes": canvis,
        "avisos": avisos,
    }
