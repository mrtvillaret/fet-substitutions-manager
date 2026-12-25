"""
Gestió de vigilàncies amb vigilant absent (Tipus A).

Quan un professor absent tenia una vigilància assignada, cal crear una
substitució de tipus VIGILANCIA_ABSENT perquè algú la cobreixi.

Distingim:
  VIGILANCIA_ABSENT (Tipus A): el vigilant és absent → cal cobrir la vigilància
  VIGILANCIA       (Tipus B): cobertura de classe derivada de vigilàncies d'examen

Nota: Anteriorment s'usava assignatura='VIGILÀNCIÀ' com a sentinel (error de
teclat inclòs). Ara s'usa el camp tipus_absencia='VIGILANCIA_ABSENT' directament.
"""

from collections import defaultdict
from datetime import date

from prioritats.repositories import NoSubstituirRepository
from substitucions.assignacio import (
    CandidateValidator,
    absents_a_hora,
    candidats_per_categoria,
    text_tipus_substitut,
)
from substitucions.encadenades import activitat_encadenada, desa_encadenada
from substitucions.files import FilaSubstitucio
from substitucions.quota import SaldoQuota
from substitucions.repositories import SubstitucioRepository
from vigilancies.repositories import VigilanciaRepository


def es_vigilancia_absent(sub: FilaSubstitucio) -> bool:
    """Retorna True si el registre és una vigilancia absent (Tipus A)."""
    return (sub.tipus_absencia or "").upper() == "VIGILANCIA_ABSENT"


def crear_vigilancia_absent(db, data: date, professor: str, hora: str, grup: str, aula: str) -> None:
    """Crea un registre de vigilancia absent (Tipus A) a la BD."""
    SubstitucioRepository.create(
        db,
        {
            "data": data,
            "hora": hora,
            "professor_absent": professor,
            "assignatura": "VIGILÀNCIA",
            "grup": grup,
            "aula": aula,
            "substitut": "",
            "tipus_substitut": "",
            "tipus_absencia": "VIGILANCIA_ABSENT",
            "comentaris": "",
        },
    )


def sincronitzar_vigilancies_absents(
    db, data: date, professor: str, substitucions_list: list, hores_actives: set
) -> int:
    """
    Sincronitza els registres Tipus A per a un professor i data:
    - Crea els que falten (professor és vigilant a hora activa i no existia Tipus A)
    - Elimina els obsolets (hora ja no és activa)

    Returns: nombre de registres Tipus A nous creats
    """
    # Detectar Tipus A existents per aquest professor
    tipus_a_existents = {
        s.hora for s in substitucions_list if s.professor_absent == professor and es_vigilancia_absent(s)
    }

    # Crear els que falten
    vigilancies_dia = VigilanciaRepository.get_by_date(db, data)
    creats = 0
    for nivell_vigs in vigilancies_dia.values():
        for vig in nivell_vigs:
            if vig.vigilant == professor and vig.hora in hores_actives and vig.hora not in tipus_a_existents:
                crear_vigilancia_absent(db, data, professor, vig.hora, vig.grups, vig.aula)
                tipus_a_existents.add(vig.hora)
                creats += 1

    # Eliminar els obsolets
    for sub in substitucions_list:
        if sub.professor_absent == professor and es_vigilancia_absent(sub) and sub.hora not in hores_actives:
            SubstitucioRepository.delete(db, int(sub.id))

    return creats


def assignar_substituts_pendents(
    db,
    data: date,
    dia_name: str,
    alliberats,
    absents: dict,
    professors_ocupats: dict,
    grups_sense_classe: dict | None = None,
    rng=None,
    quota: SaldoQuota | None = None,
    encadenades: bool = False,
) -> int:
    """
    Assigna substituts als registres Tipus A pendents (vigilant absent → cobrir slot)
    o, amb `encadenades`, a les encadenades pendents dels seus substituts
    (encadenades_dels_substituts). Usa les mateixes categories i la mateixa
    quota per franja que les substitucions normals.

    Returns: nombre d'assignacions fetes
    """
    all_subs = SubstitucioRepository.get_by_date(db, data)

    if encadenades:
        substituts = {(s.hora, s.substitut) for s in all_subs if es_vigilancia_absent(s) and s.substitut.strip()}
        pendents = [
            s
            for s in all_subs
            if s.tipus_absencia == "ENCADENADA"
            and not s.substitut.strip()
            and (s.hora, s.professor_absent) in substituts
        ]
    else:
        pendents = [s for s in all_subs if es_vigilancia_absent(s) and not (s.substitut or "").strip()]
    if not pendents:
        return 0

    # Mapejar substituts ja assignats per hora
    assignats_hora = defaultdict(set)
    for s in all_subs:
        sub_nom = s.substitut
        if sub_nom:
            assignats_hora[s.hora].add(sub_nom)

    pendents_per_hora = defaultdict(list)
    for pendent in pendents:
        pendents_per_hora[pendent.hora].append(pendent)

    assignades = 0
    selector = CandidateValidator(rng=rng, quota=quota)
    for hora, pendents_hora in pendents_per_hora.items():
        grups_hora = set(grups_sense_classe.get(hora, [])) if grups_sense_classe else set()
        disponibles = alliberats.get_tots_disponibles(dia_name, hora, grups_hora)

        # La mateixa regla de candidats i el mateix repartiment conjunt de l'hora
        # que el motor; fora qui és absent, vigila o ja substitueix a aquesta hora.
        exclosos = (
            {p.professor_absent for p in pendents_hora}
            | absents_a_hora(absents, hora)
            | assignats_hora[hora]
            | professors_ocupats.get(hora, set())
        )
        triats = selector.tria(candidats_per_categoria(disponibles), exclosos, hora, len(pendents_hora))
        for pendent, (substitut, tipus, detall) in zip(pendents_hora, triats, strict=False):
            SubstitucioRepository.update(
                db,
                int(pendent.id),
                {"substitut": substitut, "tipus_substitut": text_tipus_substitut(tipus, detall)},
            )
            assignats_hora[hora].add(substitut)
            assignades += 1

    return assignades


def encadenades_dels_substituts(db, data: date) -> int:
    """El substitut d'un vigilant absent que deixa una activitat de les
    prioritats que no és a «No substituir» (p. ex. una guàrdia) en té una
    encadenada, com qualsevol altre substitut (substitucions/encadenades.py):
    es crea, sense substitut, la que falti. Retorna quantes se n'han creat."""
    files = SubstitucioRepository.get_by_date(db, data)
    no_substituir = NoSubstituirRepository.vigents_a(db, data)
    hi_son = {(f.hora, f.professor_absent, f.assignatura) for f in files if f.tipus_absencia == "ENCADENADA"}
    creades = 0
    for fila in files:
        substitut = fila.substitut.strip()
        if not (es_vigilancia_absent(fila) and substitut):
            continue
        activitat = activitat_encadenada(fila.tipus_substitut, no_substituir)
        if activitat and (fila.hora, substitut, activitat) not in hi_son:
            desa_encadenada(db, data, fila.hora, substitut, activitat)
            hi_son.add((fila.hora, substitut, activitat))
            creades += 1
    return creades
