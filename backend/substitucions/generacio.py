"""
Generació automàtica de les substitucions d'un dia: llegeix l'estat del dia de
la BD, crida el motor (substitucions/assignacio.py) i desa el que en surt.

Dos modes:
- regenerar tot: s'esborren totes les files del dia (menys les de vigilant
  absent, VIGILANCIA_ABSENT) i es desen les que dona el motor;
- pendents: les files que ja tenen substitut es conserven tal com són i les
  pendents es tornen a fer.
"""

import logging
from datetime import date

from horari.domain import Dia
from substitucions.domain import TIPUS_COBERTURA_VIGILANCIA, DiaEscolar
from substitucions.files import (
    FilaSubstitucio,
    PropostaSubstitucio,
    clau_fila,
    fila_de_proposta,
    fila_sense_substitut,
)
from substitucions.quota import SaldoQuota, carrega_quota
from substitucions.reconciliacio import desa_candidats_quota
from substitucions.repositories import SubstitucioRepository
from substitucions.vigilancia_absent import (
    assignar_substituts_pendents as assignar_vigilancies_absents_pendents,
)
from substitucions.vigilancia_absent import (
    encadenades_dels_substituts,
    es_vigilancia_absent,
)

log = logging.getLogger(__name__)


def _substituts_de_vigilants_absents(estat: DiaEscolar) -> dict[str, set[str]]:
    """Els substituts de les files de vigilant absent, per hora: no poden
    substituir (perquè el motor no els torni a fer servir), però no són
    vigilants i no se'ls cobreix cap classe (si deixen una activitat de les
    prioritats, en fa una encadenada reconcilia_encadenades)."""
    ocupats: dict[str, set[str]] = {}
    for sub in estat.files:
        if es_vigilancia_absent(sub) and sub.substitut.strip():
            ocupats.setdefault(sub.hora, set()).add(sub.substitut)
    return ocupats


def _esborra(db, data: date, regenerar_tot: bool) -> None:
    """Regenerar tot: totes les files menys les de vigilant absent. Pendents:
    les que no tenen substitut, menys les cobertures de vigilància (que es
    reaprofiten a _desa_files_motor)."""
    for sub in SubstitucioRepository.get_by_date(db, data):
        if regenerar_tot:
            esborra = not es_vigilancia_absent(sub)
        else:
            esborra = not sub.substitut and sub.tipus_absencia not in TIPUS_COBERTURA_VIGILANCIA
        if esborra:
            SubstitucioRepository.delete(db, int(sub.id))


def _desa_files_motor(db, data: date, files_motor: list[PropostaSubstitucio], desats: dict) -> None:
    # Cobertures de vigilància que han quedat a la BD: les que tenen substitut
    # es deixen; a les pendents s'hi posa el substitut del motor, si n'hi ha.
    cobertures = [s for s in SubstitucioRepository.get_by_date(db, data) if s.tipus_absencia == "VIGILANCIA"]
    cobertes = {clau_fila(s.professor_absent, s.hora, s.assignatura, s.grup) for s in cobertures if s.substitut.strip()}
    cobertures_pendents = {
        clau_fila(s.professor_absent, s.hora, s.assignatura, s.grup): int(s.id)
        for s in cobertures
        if not s.substitut.strip()
    }

    for sub in files_motor:
        clau = clau_fila(sub.professor_absent, sub.hora, sub.assignatura, sub.grup)
        substitut = sub.substitut

        if sub.tipus_absencia == "VIGILANCIA":
            if clau in cobertes:
                continue
            if clau in cobertures_pendents:
                if substitut and substitut.strip():
                    SubstitucioRepository.update(
                        db,
                        cobertures_pendents[clau],
                        {
                            "substitut": substitut,
                            "tipus_substitut": sub.tipus_substitut,
                        },
                    )
                continue

        if clau in desats:  # ja és a la BD tal com era
            continue

        SubstitucioRepository.create(db, fila_de_proposta(data, sub))


def _desa_hores_sense_substitucio(
    db, estat: DiaEscolar, horari, files_motor: list[PropostaSubstitucio], tambe_bd: bool
) -> list[str]:
    """Desa una fila sense substitut per a les hores d'absència que no han
    generat cap substitució (p. ex. una guàrdia): així es continua sabent que
    el professor és absent. Amb `tambe_bd`, no es repeteixen les que ja són a la BD.
    Qui ja no és a l'horari del dia (p. ex. se n'havia pujat un altre per error)
    no hi pot ser absent: no se li'n desa cap, i torna a la llista."""
    fora_de_l_horari = []
    hores_desades: dict[str, set[str]] = {}
    for sub in files_motor:
        if sub.professor_absent and sub.hora:
            hores_desades.setdefault(sub.professor_absent, set()).add(sub.hora)
    if tambe_bd:
        for s in SubstitucioRepository.get_by_date(db, estat.data):
            hores_desades.setdefault(s.professor_absent, set()).add(s.hora)

    for professor, hores in estat.absents.items():
        if estat.professor_a_horari(professor) is False:
            fora_de_l_horari.append(professor)
            continue
        for hora in hores:
            if hora in hores_desades.get(professor, set()):
                continue
            activitat = horari.get_activitat(estat.nom_del_dia, hora, professor)
            if activitat and horari.grup_amagat(activitat.get("grup")):
                continue  # la classe d'un grup amagat: el professor és fora del gestor a aquella hora
            tipus = estat.absents_tipus.get((professor, hora), "ABSENCIA")
            SubstitucioRepository.create(db, fila_sense_substitut(estat.data, hora, professor, activitat, tipus))
    return fora_de_l_horari


def _resum(
    db, estat: DiaEscolar, files_motor: list[PropostaSubstitucio], regenerar_tot: bool, avisos: list[dict]
) -> dict:
    """Assignades i pendents, cada fila una sola vegada: les absències i els
    serveis, segons el motor (sap quines calen); les cobertures de vigilància
    (totes les que tenen assignatura) i les encadenades, segons la BD (el
    motor també en proposa, i les del substitut d'un vigilant absent les
    crea la generació després del motor)."""
    de_la_bd = (*TIPUS_COBERTURA_VIGILANCIA, "ENCADENADA")
    files: list[PropostaSubstitucio | FilaSubstitucio] = [s for s in files_motor if s.tipus_absencia not in de_la_bd]
    files += [
        s
        for s in SubstitucioRepository.get_by_date(db, estat.data)
        if s.tipus_absencia in de_la_bd and (s.assignatura or "")
    ]
    assignades = sum(1 for s in files if s.substitut.strip())
    pendents_detall = [
        {
            "professor": s.professor_absent,
            "hora": s.hora,
            "assignatura": s.assignatura or "",
            "grup": s.grup,
            "tipus": s.tipus_absencia,
        }
        for s in files
        if not s.substitut.strip()
    ]

    pendents = len(pendents_detall)
    return {
        "success": True,
        # El text de l'avís el munta la pantalla (Generades/Regenerades, el dia i els números)
        "nom_del_dia": estat.nom_del_dia,
        "total": assignades + pendents,
        "assignades": assignades,
        "pendents": pendents,
        "pendents_detall": pendents_detall,
        "regenerar_tot": regenerar_tot,
        "avisos": avisos,
    }


def genera_substitucions_dia(
    db, dia: Dia, regenerar_tot: bool, omplir: bool = True, rng=None, quota: SaldoQuota | None = None
) -> dict:
    """Genera i desa les substitucions del Dia. Amb `omplir=False` no es tria
    cap substitut nou, ni per al motor (GestorSubstitucions.assignar_substitucions) ni per a les
    vigilàncies d'un vigilant absent. Refà els candidats de la quota del dia."""
    data = dia.data
    if quota is None:
        quota = carrega_quota(db, data) if omplir else SaldoQuota(data)
    substitucions_mgr, horari, alliberats, _ = dia.gestors()
    estat = DiaEscolar(db, dia)
    # Les files amb substitut es conserven (només en mode pendents)
    desats = (
        {}
        if regenerar_tot
        else {clau_fila(s.professor_absent, s.hora, s.assignatura, s.grup): s for s in estat.files if s.substitut}
    )

    resultat_motor = substitucions_mgr.assignar_substitucions(
        dia=estat.nom_del_dia,
        absents=estat.absents,
        grups_sense_classe=estat.grups,
        professors_ocupats_examens={hora: set(vigs) for hora, vigs in estat.vigilants_per_hora.items()},
        altres_ocupats=_substituts_de_vigilants_absents(estat),
        substitucions_existents=desats,
        absents_tipus=estat.absents_tipus,
        omplir=omplir,
        rng=rng,
        quota=quota,
    )
    files_motor = [s for s in resultat_motor if not s.separador]

    _esborra(db, data, regenerar_tot)
    _desa_files_motor(db, data, files_motor, desats)
    fora_de_l_horari = _desa_hores_sense_substitucio(db, estat, horari, files_motor, tambe_bd=not regenerar_tot)

    # Vigilàncies d'un vigilant absent pendents: s'hi assigna substitut
    if estat.absents and omplir:
        assignar_vigilancies_absents_pendents(
            db,
            data,
            estat.nom_del_dia,
            alliberats,
            estat.absents,
            estat.vigilants_per_hora,
            grups_sense_classe=estat.grups,
            rng=rng,
            quota=quota,
        )
    # L'activitat que deixa el substitut d'un vigilant absent: l'encadenada (un
    # sol nivell, com al motor) i, si s'omple, el seu substitut
    if encadenades_dels_substituts(db, data) and omplir:
        assignar_vigilancies_absents_pendents(
            db,
            data,
            estat.nom_del_dia,
            alliberats,
            estat.absents,
            estat.vigilants_per_hora,
            grups_sense_classe=estat.grups,
            rng=rng,
            quota=quota,
            encadenades=True,
        )

    desa_candidats_quota(db, dia)
    avisos = list(getattr(substitucions_mgr, "avisos", []))
    if fora_de_l_horari:
        avisos.append({"codi": "absents_fora_de_l_horari", "params": {"professors": ", ".join(fora_de_l_horari)}})
    return _resum(db, estat, files_motor, regenerar_tot, avisos)
