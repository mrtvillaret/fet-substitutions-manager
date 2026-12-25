"""
Vigilàncies d'examen d'un dia: configuració de la pantalla, crear, editar,
esborrar, els professors disponibles per vigilar, l'assignació automàtica,
netejar i ordenar. Cada canvi de vigilants refresca les cobertures de l'hora
(substitucions/cobertures.py): un vigilant que tenia classe deixa una substitució.
"""

import json
import random
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from typing import NamedTuple

from sqlalchemy.orm import Session

from config import constants
from configuracio_examens.repositories import ConfiguracioExamenRepository, MasterConfigRepository
from errors_domini import Conflicte, NoTrobat, NoValid
from grups.disponibilitat import sense_classe
from grups.lectures import AlliberatsDelDia
from horari.domain import Dia
from noms import ordre_alfabetic
from ordre_curs import clau_curs
from prioritats.memoria import categoria_de_prioritat
from substitucions.assignacio import pes_de
from substitucions.cobertures import refresca_cobertures
from substitucions.domain import DiaEscolar
from substitucions.repositories import SubstitucioRepository
from textos import nom_net, ordre_de_les_hores
from vigilancies.analisi import analitza_vigilancies
from vigilancies.assignacio import (
    Candidat,
    Fila,
    assigna_hora,
    es_enllac,
    get_vigilancies_afinitats,
    grups_de,
    save_vigilancies_afinitats,
    titulars_de,
)
from vigilancies.context import es_auto_assignable
from vigilancies.domain import nivell_obligatori
from vigilancies.files import FilaVigilancia
from vigilancies.repositories import CAMPS_EDITABLES, VigilanciaRepository

# El tipus d'una vigilància que no és d'examen (sense titular)
VIGILANCIA = "VIGILÀNCIA"


class ConflicteVigilancia(Conflicte):
    """Algú ha modificat la vigilància des que es va llegir: porta la versió
    actual perquè la pantalla la pugui mostrar."""

    def __init__(self, vigilancia: dict):
        super().__init__("Aquest registre ha estat modificat per un altre usuari", codi="vigilancia_modificada")
        self.vigilancia = vigilancia


def _payload(vig) -> dict:
    return {
        "id": str(vig.id),
        "hora": vig.hora,
        "tipus": vig.tipus,
        "grups": vig.grups,
        "aula": vig.aula,
        "vigilant": vig.vigilant or "",
        "comentaris": vig.comentaris or "",
        "nivell": vig.nivell,
        "updated_at": vig.updated_at.isoformat() if vig.updated_at else None,
    }


def _sense_placeholder(vigilant):
    """El text del desplegable antic («-- ... --») no és un vigilant: es desa
    buit. Només a l'entrada; a la BD no n'hi ha cap (migració 0005)."""
    return vigilant if vigilant and not vigilant.startswith("--") else ""


# ------------------------------------------------------------ configuració i llistat


def config(db: Session, dia: Dia) -> dict:
    """El que necessita la pantalla: nivells, professors i hores de l'horari
    del dia, grups i aules, i els tipus d'examen ja usats."""
    horari = dia.horari

    master_config = MasterConfigRepository.get_master_config(db)

    nivells_data = master_config.get("nivells", {})
    # Només els configurats (cap, si no n'hi ha: la pantalla ho diu)
    nivells = list(nivells_data.keys())
    grups_per_nivell = {nivell: dades.get("grups", []) for nivell, dades in nivells_data.items()}
    aules = master_config.get("aules", [])

    def amb_vigilancia_primer(tipus: list[str]) -> list[str]:
        return [VIGILANCIA, *(t for t in tipus if t and t != VIGILANCIA)]

    tipus_examens_list = amb_vigilancia_primer(VigilanciaRepository.get_unique_tipus(db))

    return {
        "nivells": nivells,
        "professors": sorted(horari.professors),
        "hores": horari.hores,
        "grups_per_nivell": grups_per_nivell,
        "aules": [a for a in aules if a and a.strip()],
        "tipus_examens": tipus_examens_list,
        # Els tipus del desplegable de cada nivell: les seves assignatures o, si no en té, els ja usats
        "tipus_per_nivell": {
            nivell: amb_vigilancia_primer(dades.get("assignatures") or tipus_examens_list)
            for nivell, dades in nivells_data.items()
        },
    }


def clau_desada(vig) -> tuple:
    """L'ordre desat dins d'una hora: les files sense ordre al final i, si
    empaten, l'ordre de creació. `vig`: una fila de l’ORM o del domini."""
    return (vig.ordre is None, vig.ordre or 0, int(vig.id or 0))


def en_ordre(vigs: list[FilaVigilancia]) -> list[FilaVigilancia]:
    """Les vigilàncies en l'ordre desat dins de cada hora (les hores,
    com estiguin: les ordena qui les mostra). La pantalla i el PDF."""
    return sorted(vigs, key=clau_desada)


def llista(db: Session, data: date) -> list[FilaVigilancia]:
    """Les vigilàncies del dia en una llista plana: per hora i, dins de cada
    hora, en l'ordre desat."""
    vigilancies_dict = VigilanciaRepository.get_by_date(db, data)
    result = [v for vigs in vigilancies_dict.values() for v in vigs]
    return sorted(en_ordre(result), key=lambda x: x.hora)


def llista_per_mostrar(db: Session, dia: Dia) -> list[FilaVigilancia]:
    """Les del dia per a la pantalla: per hores en l'ordre de l'horari del dia
    (una hora que no hi és o sense horari, al final per text) i, dins de cada
    hora, en l'ordre desat."""
    dia_escolar = DiaEscolar(db, dia)
    hores = dia_escolar.horari.hores if dia_escolar.horari is not None else []
    ordre = ordre_de_les_hores(hores)
    return sorted(llista(db, dia.data), key=lambda v: ordre(v.hora))


# ------------------------------------------------------------ ordre de les files


def clau_automatica(vig) -> tuple:
    """L'ordre automàtic dins d'una hora: per curs (ordre_curs.clau_curs: etapa,
    número del nivell, grup; el mateix que Substitucions), aula i, si empaten,
    l'ordre de creació. `vig`: una fila de l’ORM o del domini."""
    return (clau_curs(vig.grups, vig.nivell), vig.aula or "", int(vig.id or 0))


def _per_hora(vigs) -> dict:
    blocs = defaultdict(list)
    for v in vigs:
        blocs[v.hora].append(v)
    return blocs


def te_ordre_manual(vigs) -> bool:
    """Si l'ordre desat d'un dia no és l'automàtic en alguna hora (s'hi ha
    retocat a mà). Una fila sense ordre compta com al final."""
    for files in _per_hora(vigs).values():
        desat = sorted(files, key=clau_desada)
        if [v.id for v in desat] != [v.id for v in sorted(files, key=clau_automatica)]:
            return True
    return False


def ordena_automaticament(vigs) -> None:
    """Desa l'ordre automàtic a totes les files (no fa commit)."""
    for files in _per_hora(vigs).values():
        for i, v in enumerate(sorted(files, key=clau_automatica)):
            v.ordre = i


def completa_ordre(vigs) -> None:
    """Les files sense ordre van al final del bloc de la seva hora, per ordre
    automàtic entre elles; les altres no es mouen (no fa commit)."""
    for files in _per_hora(vigs).values():
        seguent = max((v.ordre for v in files if v.ordre is not None), default=-1) + 1
        for v in sorted((v for v in files if v.ordre is None), key=clau_automatica):
            v.ordre = seguent
            seguent += 1


# ------------------------------------------------------------ disponibles


class Consulta(NamedTuple):
    """Una consulta del selector, amb els textos nets (buit: sense valor)."""

    hora: str
    tipus: str | None
    grups: str | None
    aula: str | None
    vigilancia_id: str | None

    @classmethod
    def neta(cls, hora, tipus=None, grups=None, aula=None, vigilancia_id=None) -> "Consulta":
        return cls(
            hora or "",
            nom_net(tipus) or None,
            nom_net(grups) or None,
            nom_net(aula) or None,
            vigilancia_id,
        )

    @property
    def clau(self) -> str:
        """La clau de la resposta en lot: la consulta en JSON (cap separador que un nom
        pugui portar); sense tipus, només compten l'hora i la fila. La torna a fer el
        frontend (useDisponiblesVigilancies.js), igual."""
        textos = [self.hora, self.tipus, self.grups, self.aula] if self.tipus else [self.hora, None, None, None]
        return json.dumps([*textos, self.vigilancia_id], ensure_ascii=False, separators=(",", ":"))


@dataclass(frozen=True)
class ContextDisponibles:
    """El que es llegeix una vegada del dia per respondre totes les consultes
    del selector de vigilants (i l'ajuda del vigilant)."""

    vigilancies: list = field(default_factory=list)
    substitucions: list = field(default_factory=list)
    # {professor: hores} i {(professor, hora): tipus d'absència}; sense vigilàncies ni encadenades
    absents_per_professor: dict[str, set[str]] = field(default_factory=dict)
    absents_tipus: dict[tuple[str, str], str] = field(default_factory=dict)
    substituts_ocupats_per_hora: dict[str, set[str]] = field(default_factory=dict)
    grups_sense_classe_per_hora: dict[str, set[str]] = field(default_factory=dict)
    absents_coberts: frozenset[str] | set[str] = field(default_factory=frozenset)
    # {hora: {professor: (assignatura, grup)}}, només de les hores consultades
    activitats_per_hora: dict[str, dict[str, tuple[str, str]]] = field(default_factory=dict)
    prioritats: set[str] = field(default_factory=set)
    professors_ordenats: list[str] = field(default_factory=list)
    # Per als titulars: només si alguna consulta és d'un examen
    config_examens: list | None = None
    abreviatures: dict | None = None
    nivells: dict | None = None


class EstatHora(NamedTuple):
    """Què fa un professor a una hora, per vigilar-hi (`estat_a_l_hora`)."""

    estat: str  # DE BAIXA, ABSENT, ALLIBERAT, DISPONIBLE, CLASSE o LLIURE
    assignatura: str
    grup: str
    tipus_absencia: str | None  # només si és ABSENT


def _context_disponibles(
    dia: Dia, db: Session, hores_consulta: set[str], necessita_titulars: bool
) -> ContextDisponibles:

    data = dia.data
    horari = dia.horari
    dia_name = horari.get_dia_name(data.weekday())

    vigilancies_dict = VigilanciaRepository.get_by_date(db, data)

    substitucions_data = SubstitucioRepository.get_by_date(db, data)
    absents_per_professor = defaultdict(set)
    absents_tipus: dict[tuple[str, str], str] = {}
    substituts_ocupats_per_hora = defaultdict(set)
    for sub in substitucions_data:
        professor, hora_sub, substitut = sub.professor_absent, sub.hora, sub.substitut
        tipus_abs = sub.tipus_absencia or "ABSENCIA"

        if hora_sub and substitut:
            substituts_ocupats_per_hora[hora_sub].add(substitut)

        if tipus_abs in ["VIGILANCIA", "ENCADENADA"]:
            continue

        if professor and hora_sub:
            absents_tipus.setdefault((professor, hora_sub), tipus_abs)
            absents_per_professor[professor].add(hora_sub)

    grups_sense_classe_raw = AlliberatsDelDia.get_by_date(db, data)
    grups_sense_classe_per_hora = {hora: set(grups or []) for hora, grups in grups_sense_classe_raw.items()}

    absents_coberts = horari.absents_coberts  # ja no hi són: no sortiran com a disponibles

    activitats_per_hora: dict[str, dict[str, tuple[str, str]]] = {}
    for hora in hores_consulta:
        activitats_per_hora[hora] = {}
        for professor in horari.professors:
            activitat = horari.get_activitat(dia_name, hora, professor) or {}
            activitats_per_hora[hora][professor] = (activitat.get("assignatura", ""), activitat.get("grup", ""))

    config_examens = files_configuracio(db) if necessita_titulars else None
    _, abreviatures, nivells = taules_de_grups(db) if necessita_titulars else (None, None, None)

    return ContextDisponibles(
        prioritats=set(constants.PRIORITATS),
        vigilancies=[v for vs in vigilancies_dict.values() for v in vs],
        substitucions=substitucions_data,
        absents_per_professor=absents_per_professor,
        absents_tipus=absents_tipus,
        substituts_ocupats_per_hora=substituts_ocupats_per_hora,
        grups_sense_classe_per_hora=grups_sense_classe_per_hora,
        absents_coberts=absents_coberts,
        activitats_per_hora=activitats_per_hora,
        config_examens=config_examens,
        abreviatures=abreviatures,
        nivells=nivells,
        professors_ordenats=sorted(horari.professors),
    )


def estat_a_l_hora(context: ContextDisponibles, hora: str, professor: str) -> EstatHora:
    """Què fa un professor a una hora, per vigilar-hi: l'estat (DE BAIXA,
    ABSENT, ALLIBERAT, DISPONIBLE, CLASSE o LLIURE), l'activitat de l'horari i,
    si és absent, el tipus d'absència. La regla és només aquí: la fan servir els
    disponibles i l'ajuda del vigilant. `context`: el de `_context_disponibles`
    amb `hora` entre les consultades."""
    assignatura, grup = context.activitats_per_hora.get(hora, {}).get(professor, ("", ""))
    tipus_absencia = None
    if professor in context.absents_coberts:
        estat = "DE BAIXA"
    elif hora in context.absents_per_professor.get(professor, set()):
        estat = "ABSENT"
        tipus_absencia = context.absents_tipus.get((professor, hora), "ABSENCIA")
    elif assignatura and sense_classe(professor, grup, context.grups_sense_classe_per_hora.get(hora, set())):
        estat = "ALLIBERAT"
    elif assignatura and not grup:
        # Una activitat sense grup: disponible si és de les prioritats (p.ex. una guàrdia)
        estat = "DISPONIBLE" if assignatura in context.prioritats else "LLIURE"
    elif assignatura and grup:
        estat = "CLASSE"
    else:
        estat = "LLIURE"
    return EstatHora(estat, assignatura, grup, tipus_absencia)


# L'ordre del desplegable per estat (el titular, si no fa classe ni és absent, va primer: 0)
_ORDRE_ESTAT = {"ALLIBERAT": 1, "DISPONIBLE": 2, "CLASSE": 3, "LLIURE": 4, "ABSENT": 5, "DE BAIXA": 6}


def _disponibles_de(
    context: ContextDisponibles, hora: str, tipus: str | None, grups: str | None, aula: str | None, vigilancia_id=None
) -> list[dict]:
    substituts_ocupats_hora = context.substituts_ocupats_per_hora.get(hora, set())
    vigilants_hora = {
        v.vigilant for v in context.vigilancies if v.vigilant and v.hora == hora and str(v.id) != str(vigilancia_id)
    }
    config_examens = context.config_examens
    titulars: frozenset[str] = frozenset()
    if config_examens is not None and tipus and tipus != VIGILANCIA:
        titulars, _ = titulars_de(config_examens, tipus, grups or "", aula or "", context.abreviatures, context.nivells)

    # El text i el color de cada opció els munta el frontend (src/opcionsDisponibles.js)
    professors_info = []
    for professor in context.professors_ordenats:
        es_titular = professor in titulars
        estat_hora = estat_a_l_hora(context, hora, professor)
        estat, assignatura = estat_hora.estat, estat_hora.assignatura
        ordre_tipus = _ORDRE_ESTAT[estat]
        if es_titular and estat not in ("CLASSE", "ABSENT", "DE BAIXA"):
            ordre_tipus = 0

        # Regla del selector: sense activitat no es busca la categoria (queda
        # fora de totes), encara que «» sigui a Prioritats.
        categoria = categoria_de_prioritat(assignatura) if assignatura else len(constants.ORDRE_PRIORITATS)
        professors_info.append(
            {
                "value": professor,
                **estat_hora._asdict(),
                "ordre_tipus": ordre_tipus,
                "categoria": categoria,
                "ja_assignat": professor in vigilants_hora,
                "es_titular": es_titular,
                "substituint": professor in substituts_ocupats_hora,
            }
        )

    # L'ordre del desplegable (la pantalla no el toca): tipus, categoria i nom natural
    professors_info.sort(key=lambda x: (x["ordre_tipus"], x["categoria"], ordre_alfabetic(x["value"])))
    return professors_info


def _respon(db: Session, dia: Dia, consultes: list[Consulta]) -> list[list[dict]]:
    """Els disponibles de cada consulta, amb una sola lectura del dia."""
    context = _context_disponibles(
        dia=dia,
        db=db,
        hores_consulta={c.hora for c in consultes},
        necessita_titulars=any(c.tipus and c.tipus != VIGILANCIA for c in consultes),
    )
    return [_disponibles_de(context, *c) for c in consultes]


def disponibles(db: Session, dia: Dia, hora: str, tipus=None, grups=None, aula=None, vigilancia_id=None) -> list[dict]:
    """Tots els professors per a una vigilància, amb el que fan a l'hora i
    ordenats per idoneïtat (titular, alliberats, disponibles...). Amb `tipus`,
    `grups` i `aula` es marca el titular de l'examen."""
    return _respon(db, dia, [Consulta.neta(hora, tipus, grups, aula, vigilancia_id)])[0]


def disponibles_en_bloc(db: Session, dia: Dia, consultes) -> dict:
    """El mateix que `disponibles` per a moltes consultes alhora:
    {clau de la consulta: [professors]}. Les repetides es responen un cop i
    les que no tenen hora, cap."""
    uniques: dict[str, Consulta] = {}
    for q in consultes:
        consulta = Consulta.neta(q.hora, q.tipus, q.grups, q.aula, q.vigilancia_id)
        if consulta.hora:
            uniques.setdefault(consulta.clau, consulta)
    if not uniques:
        return {}
    return dict(zip(uniques, _respon(db, dia, list(uniques.values())), strict=True))


# Els estats de la regla, com els retorna l'ajuda del vigilant (la pantalla els tradueix)
CODI_ESTAT = {
    "DE BAIXA": "absencia_coberta",
    "ABSENT": "absent",
    "ALLIBERAT": "alliberat",
    "DISPONIBLE": "disponible",
    "CLASSE": "classe",
    "LLIURE": "lliure",
}


def ajuda_vigilant(db: Session, dia: Dia, hora: str, professor: str) -> dict:
    """Tot el que té un professor a una hora del dia, per a l'ajuda de la
    pantalla en passar per damunt del vigilant: l'activitat de l'horari, l'estat
    per vigilar (la mateixa regla que els disponibles), les substitucions que fa
    i les vigilàncies d'aquella hora, i quantes vigilàncies porta el dia."""
    context = _context_disponibles(dia=dia, db=db, hores_consulta={hora}, necessita_titulars=False)
    estat_hora = estat_a_l_hora(context, hora, professor)
    estat = CODI_ESTAT[estat_hora.estat]
    if estat == "lliure" and professor not in dia.horari.professors:
        estat = "fora_de_l_horari"

    activitat = None
    if estat_hora.assignatura:
        dia_name = dia.horari.get_dia_name(dia.data.weekday())
        aula = (dia.horari.get_activitat(dia_name, hora, professor) or {}).get("aula") or ""
        activitat = {"assignatura": estat_hora.assignatura, "grup": estat_hora.grup, "aula": aula}

    substitucions = [
        {
            "professor_absent": sub.professor_absent or "",
            "assignatura": sub.assignatura,
            "grup": sub.grup,
            "aula": sub.aula,
        }
        for sub in context.substitucions
        if sub.hora == hora and sub.substitut == professor
    ]

    del_professor = [vig for vig in context.vigilancies if vig.vigilant == professor]
    vigilancies_hora = [
        {"id": vig.id, "tipus": vig.tipus or "", "grups": vig.grups or "", "aula": vig.aula or ""}
        for vig in en_ordre(del_professor)
        if vig.hora == hora
    ]

    return {
        "professor": professor,
        "hora": hora,
        "estat": estat,
        "activitat": activitat,
        "tipus_absencia": estat_hora.tipus_absencia,
        "substitucions": substitucions,
        "vigilancies_hora": vigilancies_hora,
        "vigilancies_dia": len(del_professor),
    }


# ------------------------------------------------------------ crear, editar i esborrar


def crea(db: Session, data: date, vigilancia) -> dict:
    """Desa una vigilància nova i retorna com ha quedat (amb l'id de la BD)."""
    vigilancia_data = {
        "hora": vigilancia.hora,
        "tipus": vigilancia.tipus,
        "grups": vigilancia.grups,
        "aula": vigilancia.aula,
        "vigilant": _sense_placeholder(vigilancia.vigilant),
        "comentaris": vigilancia.comentaris,
        "nivell": nivell_obligatori(vigilancia.nivell),
    }

    nova_vig = VigilanciaRepository.create(db, data, vigilancia_data)
    if vigilancia.despres_de:
        _posa_despres_de(db, data, nova_vig, vigilancia.despres_de)
    _refresca_i_desa(db, data, {vigilancia.hora})

    # ID de la BD, el mateix que retorna el llistat
    return _payload(nova_vig)


def _posa_despres_de(db: Session, data: date, nova, referencia: str) -> None:
    """Mou la fila `nova` (que acaba de crear-se al final del bloc) just a sota
    de la fila `referencia`, que ha de ser de la mateixa hora (no fa commit).
    Només canvia l'ordre de les files que es mouen."""
    de_lhora = sorted(
        (v for v in VigilanciaRepository.del_dia(db, data) if v.hora == nova.hora and v.id != nova.id),
        key=clau_desada,
    )
    posicio = next((i for i, v in enumerate(de_lhora) if str(v.id) == str(referencia)), None)
    if posicio is None:
        raise NoValid("La fila de referència no és d'aquesta hora", codi="fila_referencia_no_valida")
    de_lhora.insert(posicio + 1, nova)
    for i, v in enumerate(de_lhora):
        if v.ordre != i:
            v.ordre = i


def _comprova_versio(vig_abans, updated_at, falta: str) -> None:
    if not updated_at:
        raise NoValid(falta, codi="falta_updated_at_vigilancia")
    if not vig_abans:
        raise NoTrobat("Vigilància no trobada", codi="vigilancia_no_trobada")
    current_ts = vig_abans.updated_at.isoformat() if vig_abans.updated_at else None
    if updated_at != current_ts:
        raise ConflicteVigilancia(_payload(vig_abans))


def _conflicte(db: Session, data: date, vig_abans) -> ConflicteVigilancia:
    """La fila ha canviat entre la lectura i el desat: desfà la sessió i
    retorna el conflicte amb la versió actual (o l'anterior, si ja no hi és)."""
    anterior = _payload(vig_abans)
    db.rollback()
    actual = VigilanciaRepository.get_by_id(db, data, anterior["id"])
    return ConflicteVigilancia(_payload(actual) if actual else anterior)


def _refresca_i_desa(db: Session, data: date, hores) -> None:
    """Refresca les cobertures de les hores tocades (un vigilant que tenia
    classe deixa una substitució: substitucions/cobertures.py) i desa."""
    for hora in sorted({h for h in hores if h}):
        refresca_cobertures(data, hora, db)
    db.commit()


def edita(db: Session, data: date, vig_id: int, edicio) -> str | None:
    """Canvia els camps que porta `edicio` i retorna el nou updated_at. Sense
    `force`, l'updated_at ha de ser el que es va llegir."""
    updates = {}
    for camp in CAMPS_EDITABLES:
        valor = getattr(edicio, camp)
        if valor is not None:
            updates[camp] = _sense_placeholder(valor) if camp == "vigilant" else valor

    vig_abans = VigilanciaRepository.get_by_id(db, data, vig_id)
    # L'hora d'abans s'ha de llegir ara: update_by_id modifica aquest mateix
    # objecte, i després ja tindria l'hora nova (i la cobertura de l'hora
    # antiga no es recalculava mai)
    hora_abans = vig_abans.hora if vig_abans else None

    if vig_abans:
        nivell_obligatori(updates.get("nivell", vig_abans.nivell))

    if not edicio.force:
        _comprova_versio(vig_abans, edicio.updated_at, "Falta el camp updated_at per comprovar conflictes")

    vig_updated = VigilanciaRepository.update_by_id(
        db,
        data,
        vig_id,
        updates,
        updated_at_esperat=None if edicio.force else edicio.updated_at,
    )
    if vig_updated is None and not edicio.force:
        raise _conflicte(db, data, vig_abans)

    if not vig_updated:
        raise NoTrobat("Vigilància no trobada", codi="vigilancia_no_trobada")

    _refresca_i_desa(db, data, {hora_abans, updates.get("hora")})

    return vig_updated.updated_at.isoformat() if vig_updated.updated_at else None


def esborra(db: Session, data: date, vig_id: int, updated_at: str | None = None, force: bool = False) -> None:
    vig_abans = VigilanciaRepository.get_by_id(db, data, vig_id)

    if not force:
        _comprova_versio(vig_abans, updated_at, "Falta el paràmetre updated_at per comprovar conflictes")

    if not VigilanciaRepository.delete_by_id(db, data, vig_id, updated_at_esperat=None if force else updated_at):
        if not force:
            raise _conflicte(db, data, vig_abans)
        raise NoTrobat("Vigilància no trobada", codi="vigilancia_no_trobada")

    _refresca_i_desa(db, data, {vig_abans.hora if vig_abans else None})


# ------------------------------------------------------------ assignació automàtica


def _atzar() -> random.Random:
    """L'atzar que desfà els empats. Els tests el substitueixen per un amb
    llavor fixa. Un Random propi (no el global de substitucions.services._atzar,
    que l'arnès de substitucions fixa amb random.seed): no s'han d'unificar."""
    return random.Random()  # noqa: S311 desfà empats, no criptogràfic


def files_configuracio(db: Session) -> list:
    """Les files de la configuració d'exàmens: [{assignatura, grup, aula, titular}]."""
    return ConfiguracioExamenRepository.get_all(db)


def taules_de_grups(db: Session):
    """De la configuració d'exàmens: {grup: nivell}, {abreviatura: [grups]} i
    {nivell: [grups]}."""
    master = MasterConfigRepository.get_master_config(db)
    nivells = {codi: list(dades.get("grups", [])) for codi, dades in master.get("nivells", {}).items()}
    nivell_de = {g: codi for codi, grups in nivells.items() for g in grups}
    abreviatures = {
        abreviatura: [g.strip() for g in originals.split(",") if g.strip()]
        for originals, abreviatura in master.get("abreviatures", {}).items()
    }
    return nivell_de, abreviatures, nivells


def calcula_assignacio(db: Session, dia: Dia, data: date, amb_guardia: bool, rng=None) -> dict:
    """L'assignació sencera del dia, hora per hora, sense desar res:
    {"vigilants": {id de la fila: professor}, "titulars": {id: titulars
    possibles}, "hora_lliure": [titulars que no s'hi han posat perquè tenien
    l'hora lliure], "sense_titular": [files sense un titular configurat, amb
    el motiu]}. Les files que ja tenen vigilant no es toquen."""

    rng = rng or _atzar()
    horari = dia.horari
    nivell_de, abreviatures, nivells = taules_de_grups(db)
    propers = {fila["base"]: fila["ordre"] for fila in get_vigilancies_afinitats(db)}
    config = files_configuracio(db)
    n_categories = len(constants.ORDRE_PRIORITATS) + 1
    professors = sorted(horari.professors)

    per_hora = defaultdict(list)
    for vig in llista(db, data):
        per_hora[vig.hora].append(vig)
    # Qui és absent i qui té classe: la mateixa regla i les mateixes dades que el desplegable
    context = _context_disponibles(dia, db, set(per_hora), necessita_titulars=False)

    vigilants, titulars, hora_lliure, sense_titular = {}, {}, [], []
    for hora in sorted(per_hora):
        files_hora = per_hora[hora]
        for v in files_hora:
            if v.tipus == VIGILANCIA:
                continue
            possibles, motiu = titulars_de(config, v.tipus, v.grups, v.aula, abreviatures, nivells)
            titulars[v.id] = possibles
            if motiu:
                sense_titular.append(
                    {
                        "vigilancia_id": v.id,
                        "hora": hora,
                        "grups": v.grups,
                        "tipus": v.tipus,
                        "motiu": motiu,
                    }
                )
        ocupats = {v.vigilant for v in files_hora if v.vigilant}
        lliures = [v for v in files_hora if not v.vigilant]
        if not lliures:
            continue

        # Volgut (decidit el 12/12): qui ja fa una substitució a aquesta hora també
        # pot vigilar. En desar, la substitució queda pendent i el full de
        # Substitucions, el que es consulta i s'imprimeix, ho mostra.
        candidats, sense_activitat = [], set()
        for professor in professors:
            if professor in ocupats:
                continue
            estat = estat_a_l_hora(context, hora, professor)
            if estat.estat == "ALLIBERAT":
                alliberat, tipus = True, "alliberat"
            elif estat.estat == "DISPONIBLE":
                alliberat, tipus = False, estat.assignatura
            else:
                if estat.estat == "LLIURE" and not estat.assignatura and not estat.grup:
                    sense_activitat.add(professor)
                continue
            # Una classe amb el codi d'un nivell compta amb cada grup del nivell (com les files)
            grups_classe = grups_de(estat.grup, abreviatures, nivells)
            candidats.append(
                Candidat(
                    nom=professor,
                    alliberat=alliberat,
                    grups_classe=grups_classe,
                    nivells={nivell_de[g] for g in grups_classe if g in nivell_de},
                    preferencia_guardia=(n_categories - categoria_de_prioritat(tipus)) * 1000 + pes_de(tipus),
                    autoassignable=es_auto_assignable(tipus),
                )
            )

        files = [
            Fila(
                id=v.id or "",
                grups=grups_de(v.grups, abreviatures, nivells),
                nivell=v.nivell,
                titulars=titulars.get(v.id, frozenset()),
                enllac=es_enllac(v.aula),
            )
            for v in lliures
        ]
        triats = assigna_hora(files, candidats, propers, amb_guardia, rng)
        vigilants.update(triats)
        # Les files sense cap titular posat, amb un titular que tenia l'hora lliure
        for v in lliures:
            possibles = titulars.get(v.id, frozenset())
            if triats.get(v.id) in possibles:
                continue
            for titular in sorted(possibles & sense_activitat):
                hora_lliure.append(
                    {
                        "vigilancia_id": v.id,
                        "hora": hora,
                        "grups": v.grups,
                        "tipus": v.tipus,
                        "titular": titular,
                    }
                )
    return {"vigilants": vigilants, "titulars": titulars, "hora_lliure": hora_lliure, "sense_titular": sense_titular}


def _desa(db: Session, data: date, posar: dict) -> None:
    """Desa els vigilants {id: professor} i refresca les cobertures de les
    hores que han canviat."""
    hores = set()
    for vig_id, professor in posar.items():
        vig = VigilanciaRepository.update_by_id(db, data, vig_id, {"vigilant": professor})
        if vig:
            hores.add(vig.hora)
    _refresca_i_desa(db, data, hores)


def _pendents(db: Session, data: date) -> int:
    return sum(1 for v in llista(db, data) if not v.vigilant)


def assigna_titulars(db: Session, dia: Dia, rng=None) -> dict:
    """Posa NOMÉS els titulars, a la fila que els toca segons l'assignació
    sencera de cada hora (un titular de diversos grups va on deixa més
    professors al seu grup). Els titulars amb l'hora lliure no s'hi posen:
    surten a `titulars_hora_lliure` perquè ho decideixi qui fa les vigilàncies.
    `vigilancies_sense_titular`: les files que la configuració d'exàmens no
    deixa definides (cap fila per al grup, o diversos titulars possibles)."""
    data = dia.data
    if not VigilanciaRepository.get_by_date(db, data):
        return {"assigned_count": 0, "remaining_count": 0, "sense_vigilancies": True}

    calcul = calcula_assignacio(db, dia, data, amb_guardia=False, rng=rng)
    posar = {i: p for i, p in calcul["vigilants"].items() if p in calcul["titulars"].get(i, ())}
    _desa(db, data, posar)
    assigned_count, remaining_count = len(posar), _pendents(db, data)
    return {
        "assigned_count": assigned_count,
        "remaining_count": remaining_count,
        "titulars_hora_lliure": calcul["hora_lliure"],
        "vigilancies_sense_titular": calcul["sense_titular"],
    }


def assigna_pendents(db: Session, dia: Dia, disponibles: bool = False, rng=None) -> dict:
    """Omple les vigilàncies pendents (veure vigilancies/assignacio.py): amb
    `disponibles`, també amb professors de guàrdia i altres activitats de les
    prioritats; si no, només amb alliberats (i els titulars)."""
    data = dia.data
    if not VigilanciaRepository.get_by_date(db, data):
        return {"assigned_count": 0, "remaining_count": 0, "sense_vigilancies": True}

    posar = calcula_assignacio(db, dia, data, amb_guardia=disponibles, rng=rng)["vigilants"]
    _desa(db, data, posar)
    assigned_count, remaining_count = len(posar), _pendents(db, data)
    return {"assigned_count": assigned_count, "remaining_count": remaining_count}


# ------------------------------------------------------------ netejar i ordenar


def buida_vigilants(db: Session, data: date) -> int:
    """Treu tots els vigilants del dia (es queden tipus, grups i aules) i
    retorna quants n'ha tret."""
    vigilancies = VigilanciaRepository.amb_vigilant(db, data)

    for vig in vigilancies:
        vig.vigilant = ""
    _refresca_i_desa(db, data, {vig.hora for vig in vigilancies})

    return len(vigilancies)


def ordena(db: Session, data: date) -> int:
    """«Ordena»: desa l'ordre automàtic (dins de cada hora, nivell, grup i
    aula) i retorna quantes files hi ha. Els retocs fets a mà es perden: la
    pantalla ho ha de confirmar abans si `ordre_manual`."""
    vigs = VigilanciaRepository.del_dia(db, data)
    if not vigs:
        data_iso = data.isoformat()
        raise NoTrobat(f"No hi ha vigilàncies per {data_iso}", codi="sense_vigilancies", params={"data": data_iso})
    ordena_automaticament(vigs)
    db.commit()
    return len(vigs)


def ordre_manual(db: Session, data: date) -> bool:
    """Si l'ordre desat del dia té retocs fets a mà (no és l'automàtic)."""
    return te_ordre_manual(VigilanciaRepository.del_dia(db, data))


def desa_ordre(db: Session, data: date, hora: str, ids: list) -> None:
    """L'ordre de les files d'una hora, tal com ve (`ids`, de la primera a
    l'última). Han de ser exactament les files d'aquella hora: una fila d'una
    altra hora és un error (400); si en falta o en sobra alguna, algú ha
    canviat el dia mentrestant (409) i cal tornar-lo a carregar."""
    ids = [str(i) for i in ids]
    if len(set(ids)) != len(ids):
        raise NoValid("Hi ha files repetides", codi="ordre_files_repetides")
    del_dia = {str(v.id): v for v in VigilanciaRepository.del_dia(db, data)}
    if any(i in del_dia and del_dia[i].hora != hora for i in ids):
        raise NoValid("Només es poden ordenar les files d'una mateixa hora", codi="ordre_altra_hora")
    de_lhora = {i for i, v in del_dia.items() if v.hora == hora}
    if set(ids) != de_lhora:
        raise Conflicte(
            "Les files d'aquesta hora han canviat: torna a carregar les vigilàncies", codi="ordre_desactualitzat"
        )
    for posicio, i in enumerate(ids):
        del_dia[i].ordre = posicio
    db.commit()


# ---------------------------------------------------------------- afinitats


def afinitats(db: Session) -> list:
    """Les afinitats entre nivells, per a l'assignació de vigilants."""
    return get_vigilancies_afinitats(db)


def desa_afinitats(db: Session, afinitats: list) -> list:
    """Format: [{base, ordre:[...]}] (el valida l'esquema); retorna les desades
    (normalitzades)."""
    resultat = save_vigilancies_afinitats(db, afinitats)
    db.commit()
    return resultat


def analisi(db: Session, dia: Dia) -> list[dict]:

    return analitza_vigilancies(DiaEscolar(db, dia))
