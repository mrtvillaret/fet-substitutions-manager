"""Els recomptes de les substitucions, en un sol lloc: els fan servir els
informes PDF (pdf/services.py), les Estadístiques i el «(n/total)» del
desplegable de substituts (substitucions/consultes.py).

Les absències i la cobertura compten les files que es veuen a la pantalla
Substitucions (`substitucions_reals`, amb la regla de la pantalla:
`es_visible_a_substitucions`); les substitucions fetes, totes les files amb
substitut (`substitucions_fetes`). Cada apartat (resum, per mes, per
professor, per dia i hora, per grup) és una funció que rep aquesta
llista i es pot provar sense BD.
"""

from collections import Counter, defaultdict
from collections.abc import Collection
from datetime import date

from sqlalchemy.orm import Session

from cursos.repositories import CursRepository
from errors_domini import MissingXmlError
from grups.lectures import AlliberatsDelDia
from horari.domain import Dia
from horari.repositories import XMLVersionRepository
from noms import ordre_alfabetic
from ordre_curs import clau_curs
from prioritats.repositories import NoSubstituirRepository
from recomptes.repositories import RecomptesRepository
from substitucions.files import FilaSubstitucio
from substitucions.visibilitat import es_visible_a_substitucions
from textos import normalitzar_hora
from vigilancies.analisi import grup_i_aula_compatibles
from vigilancies.files import FilaVigilancia

# ===== Les substitucions que compten =====


def a_les_hores(hora: str, hores: Collection[str] | None) -> bool:
    """Si la fila és d'una de les `hores` (franges de l'horari, normalitzades);
    sense `hores`, totes."""
    return hores is None or normalitzar_hora((hora or "").strip()) in hores


def substitucions_reals(
    db: Session, data_inici: date, data_final: date, hores: Collection[str] | None = None
) -> list[FilaSubstitucio]:
    """Les files de l'interval que es veuen a la pantalla Substitucions
    (es_visible_a_substitucions, la mateixa regla que la pantalla), de tots
    els tipus, per data i per ordre de creació: d'aquí surten les absències i
    la cobertura. Amb `hores`, només les d'aquestes franges. «No substituir»,
    el vigent a la data de cada fila."""
    vigencia = NoSubstituirRepository.vigencia(db)
    files = [
        s for s in RecomptesRepository.substitucions_entre(db, data_inici, data_final) if a_les_hores(s.hora, hores)
    ]
    dates = {data_de(s) for s in files}
    alliberats_per_data = AlliberatsDelDia.get_entre_dates(db, list(dates))
    no_sub_per_data = {d: vigencia.a(d) for d in dates}
    visibles = []
    for fila in files:
        dia = data_de(fila)
        if es_visible_a_substitucions(fila, no_sub_per_data[dia], alliberats_per_data[dia].get(fila.hora, [])):
            visibles.append(fila)
    return visibles


# Les absències (i la cobertura) només compten les hores en què falta un
# professor amb classe: les marcades com a absència o servei. La vigilància
# de vigilant absent es pot resoldre reassignant-la (sense substitució), i a
# les encadenades i les vigilàncies no falta ningú (FUNCIONAMENT.md, apartat 6).
TIPUS_D_ABSENCIA = ("ABSENCIA", "SERVEI")


def substitucions_fetes(
    db: Session, data_inici: date | None, data_final: date | None, hores: Collection[str] | None = None
) -> list[FilaSubstitucio]:
    """Les substitucions fetes de l'interval: totes les files amb substitut,
    de qualsevol tipus (també encadenades i vigilàncies), sense els filtres
    de «No substituir» ni d'alliberats: si té substitut, algú hi ha anat.
    Mesuren la feina de cada professor; no són la cobertura (FUNCIONAMENT.md,
    apartat 6). Amb `hores`, només les d'aquestes franges."""
    return [
        s for s in RecomptesRepository.amb_substitut_entre(db, data_inici, data_final) if a_les_hores(s.hora, hores)
    ]


def es_absencia_o_servei(s: FilaSubstitucio) -> bool:
    return s.tipus_absencia in TIPUS_D_ABSENCIA


def absencies_i_serveis(subs_reals: list[FilaSubstitucio]) -> list[FilaSubstitucio]:
    """Les absències i els serveis: el que compta a les absències i a la
    cobertura."""
    return [s for s in subs_reals if es_absencia_o_servei(s)]


def nom_absent(s: FilaSubstitucio) -> str:
    return (s.professor_absent or "").strip()


def nom_substitut(s: FilaSubstitucio) -> str:
    return (s.substitut or "").strip()


def data_de(fila: FilaSubstitucio | FilaVigilancia) -> date:
    """La data de les files llegides de la base de dades."""
    assert fila.data is not None
    return fila.data


def _nom_mes(s: FilaSubstitucio, mesos_nom: dict) -> str:
    d = data_de(s)
    return f"{mesos_nom[d.month]} {d.year}"


# ===== Un apartat per funció =====


def cobertura(subs_reals: list[FilaSubstitucio]) -> dict:
    """Absències, serveis, quantes s'havien de cobrir i quantes tenen
    substitut (de les absències i els serveis: absencies_i_serveis)."""
    cobertes = sum(1 for s in subs_reals if nom_substitut(s))
    return {
        "absencies": sum(1 for s in subs_reals if s.tipus_absencia == "ABSENCIA"),
        "serveis": sum(1 for s in subs_reals if s.tipus_absencia == "SERVEI"),
        "a_cobrir": len(subs_reals),
        "cobertes": cobertes,
        "percentatge": cobertes / len(subs_reals) * 100 if subs_reals else 0,
        "dies": len({s.data for s in subs_reals}),
    }


def resum(subs_reals: list[FilaSubstitucio], total_baixes: int) -> dict:
    """Els totals de la portada de l'informe de direcció."""
    c = cobertura(subs_reals)
    return {
        "total_absencies": c["absencies"],
        "total_serveis": c["serveis"],
        "total_baixes": total_baixes,
        "total_substitucions": c["cobertes"],
        "total_necessiten": c["a_cobrir"],
        "cobertura_pct": c["percentatge"],
        "dies_actius": c["dies"],
    }


def per_mes(subs_reals: list[FilaSubstitucio], mesos_nom: dict) -> list[dict]:
    """Absències, serveis i substitucions fetes de cada mes, per ordre. Un mes
    només hi surt si té alguna absència o algun servei. La cobertura es
    calcula com la global: fetes / absències + serveis."""
    per_mes_raw: defaultdict[tuple[int, int], dict[str, int]] = defaultdict(
        lambda: {"absencies": 0, "serveis": 0, "substitucions": 0}
    )
    for s in subs_reals:
        d = data_de(s)
        clau = (d.year, d.month)
        if s.tipus_absencia == "ABSENCIA":
            per_mes_raw[clau]["absencies"] += 1
        elif s.tipus_absencia == "SERVEI":
            per_mes_raw[clau]["serveis"] += 1
        if nom_substitut(s):
            per_mes_raw[clau]["substitucions"] += 1

    mesos = []
    for (any_, mes), v in sorted(per_mes_raw.items()):
        total_m = v["absencies"] + v["serveis"]
        mesos.append(
            {
                "mes": f"{mesos_nom[mes]} {any_}",
                "absencies": v["absencies"],
                "serveis": v["serveis"],
                "substitucions": v["substitucions"],
                "cobertura": v["substitucions"] / total_m * 100 if total_m else 0,
            }
        )
    return mesos


def per_comptador(comptador: str = "total"):
    """La clau d'ordre dels rànquings: de més a menys `comptador` i, en
    empat, per ordre alfabètic natural del nom, a la web i als PDF."""
    return lambda x: (-x[comptador], ordre_alfabetic(x["nom"]))


def professors_absencies(subs_reals: list[FilaSubstitucio]) -> list[dict]:
    """Absències i serveis de cada professor absent, de més a menys (els
    empats, per ordre alfabètic)."""
    per_professor: defaultdict[str, dict[str, int]] = defaultdict(lambda: {"absencies": 0, "serveis": 0})
    for s in subs_reals:
        prof = nom_absent(s)
        if not prof:
            continue
        if s.tipus_absencia == "ABSENCIA":
            per_professor[prof]["absencies"] += 1
        elif s.tipus_absencia == "SERVEI":
            per_professor[prof]["serveis"] += 1
    return sorted(
        [{"nom": p, **v, "total": v["absencies"] + v["serveis"]} for p, v in per_professor.items()],
        key=per_comptador(),
    )


def professors_substitucions(fetes: list[FilaSubstitucio]) -> list[dict]:
    """Substitucions fetes (substitucions_fetes) per cada professor, de més a
    menys (els empats, per ordre alfabètic)."""
    per_professor: defaultdict[str, int] = defaultdict(int)
    for s in fetes:
        sub = nom_substitut(s)
        if sub:
            per_professor[sub] += 1
    return sorted([{"nom": p, "total": n} for p, n in per_professor.items()], key=per_comptador())


def vigilancies_per_resultat(vigilancies: list[FilaVigilancia], substitucions: list[FilaSubstitucio]) -> dict:
    """Les vigilàncies d'examen per resultat (FUNCIONAMENT.md, apartat 5).
    Cada vigilància és coberta si hi va el vigilant (assignat i no falta) o
    si té una fila de vigilant absent amb substitut que és d'aquella
    vigilància (grup i aula compatibles, com a la revisió) i el substitut no
    falta a aquella hora; si no, descoberta. El vigilant (o el substitut) falta
    si té una absència, un servei o una fila de vigilant absent a aquella hora
    (`substitucions`: les de l'interval; només compten les d'absència, de
    servei i de vigilant absent). Les vigilàncies fetes per professor són
    només les del vigilant que hi va: qui cobreix la fila de vigilant absent
    ho té a les substitucions fetes."""

    def clau(data: date, hora: str, professor: str | None) -> tuple[date, str, str]:
        return data, normalitzar_hora((hora or "").strip()), (professor or "").strip()

    falta: set[tuple[date, str, str]] = set()
    cobertures: defaultdict[tuple[date, str, str], list[FilaSubstitucio]] = defaultdict(list)
    for s in substitucions:
        c = clau(data_de(s), s.hora, s.professor_absent)
        if s.tipus_absencia in (*TIPUS_D_ABSENCIA, "VIGILANCIA_ABSENT"):
            falta.add(c)
        if s.tipus_absencia == "VIGILANCIA_ABSENT" and nom_substitut(s):
            cobertures[c].append(s)

    def coberta(v: FilaVigilancia, c: tuple[date, str, str]) -> bool:
        return any(
            grup_i_aula_compatibles(s, v) and clau(c[0], c[1], nom_substitut(s)) not in falta for s in cobertures[c]
        )

    resultat = {"total": 0, "vigilant": 0, "substitut": 0, "descobertes": 0}
    fetes: defaultdict[str, int] = defaultdict(int)
    for v in vigilancies:
        c = clau(data_de(v), v.hora, v.vigilant)
        resultat["total"] += 1
        if c[2] and c not in falta:
            resultat["vigilant"] += 1
            fetes[c[2]] += 1
        elif c[2] and coberta(v, c):
            resultat["substitut"] += 1
        else:
            resultat["descobertes"] += 1
    cobertes = resultat["vigilant"] + resultat["substitut"]
    return {
        **resultat,
        "cobertes": cobertes,
        "percentatge": cobertes / resultat["total"] * 100 if resultat["total"] else 0,
        "dies": len({v.data for v in vigilancies}),
        "fetes_per_professor": dict(fetes),
    }


def vigilancies_entre(
    db: Session, data_inici: date, data_final: date, hores: Collection[str] | None = None
) -> tuple[list[FilaVigilancia], dict]:
    """Les vigilàncies de l'interval (amb `hores`, només les d'aquestes
    franges) i el seu resultat (vigilancies_per_resultat)."""
    vigilancies = [
        v for v in RecomptesRepository.vigilancies_entre(db, data_inici, data_final) if a_les_hores(v.hora, hores)
    ]
    # Només les files que fan faltar un vigilant o el cobreixen; sense
    # vigilàncies, cap (el resultat és el mateix)
    substitucions = (
        RecomptesRepository.dels_tipus_entre(db, data_inici, data_final, (*TIPUS_D_ABSENCIA, "VIGILANCIA_ABSENT"))
        if vigilancies
        else []
    )
    return vigilancies, vigilancies_per_resultat(vigilancies, substitucions)


def balanc_per_professor(
    absencies_reals: list[FilaSubstitucio],
    fetes: list[FilaSubstitucio],
    vigilancies_fetes: dict[str, int] | None = None,
) -> list[dict]:
    """Per a cada professor: absències i serveis, substitucions fetes,
    vigilàncies fetes (vigilancies_per_resultat) i el balanç = substitucions
    fetes − absències (els serveis no resten, són feina per al centre). Cada
    hora compta igual (cap franja, com el pati, no hi té un pes diferent). Per
    balanç i, en empat, per ordre alfabètic."""
    files: defaultdict[str, dict[str, int]] = defaultdict(
        lambda: {"absencies": 0, "serveis": 0, "substitucions_fetes": 0, "vigilancies_fetes": 0}
    )
    for s in absencies_reals:
        if prof := nom_absent(s):
            files[prof]["absencies" if s.tipus_absencia == "ABSENCIA" else "serveis"] += 1
    for s in fetes:
        files[nom_substitut(s)]["substitucions_fetes"] += 1
    for prof, n in (vigilancies_fetes or {}).items():
        files[prof]["vigilancies_fetes"] += n
    return sorted(
        [
            {
                "nom": p,
                **v,
                "total_absencies": v["absencies"] + v["serveis"],
                "balanc": v["substitucions_fetes"] - v["absencies"],
            }
            for p, v in files.items()
        ],
        key=lambda x: (-x["balanc"], ordre_alfabetic(x["nom"])),
    )


def per_dia_i_hora(subs_reals: list[FilaSubstitucio]) -> tuple[dict, dict]:
    """Substitucions («absencies») i cobertes («substitucions») per hora i per
    dia de la setmana i hora. El dia és l'índex (0 = dilluns): el nom el posa
    el PDF en el seu idioma."""
    per_hora: defaultdict[str, dict[str, int]] = defaultdict(lambda: {"absencies": 0, "substitucions": 0})
    per_dia_hora: defaultdict[tuple[int, str], dict[str, int]] = defaultdict(
        lambda: {"absencies": 0, "substitucions": 0}
    )
    for s in subs_reals:
        dia = data_de(s).weekday()
        hora = normalitzar_hora(s.hora or "") or "Desconeguda"
        cobert = bool(nom_substitut(s))
        for comptador in (per_hora[hora], per_dia_hora[(dia, hora)]):
            comptador["absencies"] += 1
            if cobert:
                comptador["substitucions"] += 1
    return dict(per_hora), dict(per_dia_hora)


def mesos_de(subs: list[FilaSubstitucio], mesos_nom: dict) -> list[str]:
    """Els mesos (nom i any) de les files, per ordre."""
    claus = sorted({(dia.year, dia.month) for dia in map(data_de, subs)})
    return [f"{mesos_nom[mes]} {any_}" for any_, mes in claus]


def per_professor_i_mes(
    absencies_reals: list[FilaSubstitucio],
    fetes: list[FilaSubstitucio],
    absents: list[str],
    substituts: list[str],
    mesos: list[str],
    mesos_nom: dict,
) -> tuple[dict, dict, dict]:
    """Les taules professor × mes: absències i serveis dels `absents` (de
    `absencies_reals`), i substitucions fetes pels `substituts` (de `fetes`).
    Els mesos de totes aquestes files són a `mesos` (mesos_de)."""
    absencies = {p: dict.fromkeys(mesos, 0) for p in absents}
    serveis = {p: dict.fromkeys(mesos, 0) for p in absents}
    substitucions = {p: dict.fromkeys(mesos, 0) for p in substituts}
    for s in absencies_reals:
        prof = nom_absent(s)
        if prof in absencies:
            if s.tipus_absencia == "ABSENCIA":
                absencies[prof][_nom_mes(s, mesos_nom)] += 1
            elif s.tipus_absencia == "SERVEI":
                serveis[prof][_nom_mes(s, mesos_nom)] += 1
    for s in fetes:
        sub = nom_substitut(s)
        if sub in substitucions:
            substitucions[sub][_nom_mes(s, mesos_nom)] += 1
    return absencies, serveis, substitucions


def percentatge(cobertes: int, absencies: int) -> int:
    return round(cobertes / absencies * 100) if absencies else 0


def grup_de(s: FilaSubstitucio) -> str:
    """El grup de la fila; buit si no en té («-» o buit)."""
    grup = (s.grup or "").strip()
    return "" if grup == "-" else grup


def per_grup(subs_reals: list[FilaSubstitucio]) -> dict[str, dict]:
    """Substitucions i cobertes de cada grup, en l'ordre en què surten. Les
    substitucions sense grup no hi compten."""
    grups: defaultdict[str, dict[str, int]] = defaultdict(lambda: {"absencies": 0, "cobertes": 0})
    for s in subs_reals:
        if grup := grup_de(s):
            grups[grup]["absencies"] += 1
            if nom_substitut(s):
                grups[grup]["cobertes"] += 1
    return dict(grups)


def impacte_per_grup(subs_reals: list[FilaSubstitucio], mesos: list[str], mesos_nom: dict) -> dict:
    """Absències i cobertura per grup, i absències per grup i mes.

    L'ordre és el de la taula de Substitucions (`ordre_curs.clau_curs`) i no
    depèn de la configuració d'exàmens. Les files sense grup no hi compten.
    """
    grups = per_grup(subs_reals)
    per_grup_mes = {}
    for s in subs_reals:
        grup = grup_de(s)
        if not grup:
            continue
        if grup not in per_grup_mes:
            per_grup_mes[grup] = dict.fromkeys(mesos, 0)
        mes = _nom_mes(s, mesos_nom)
        if mes in mesos:  # un mes sense absències, serveis ni cobertes no hi és
            per_grup_mes[grup][mes] += 1

    return {
        "per_grup_mes": per_grup_mes,
        "mesos": mesos,
        "grups_ordenats": sorted(
            [
                {
                    "nom": g,
                    **v,
                    "pendents": v["absencies"] - v["cobertes"],
                    "pct": percentatge(v["cobertes"], v["absencies"]),
                }
                for g, v in grups.items()
            ],
            key=lambda x: clau_curs(x["nom"]),
        ),
    }


def dades_professors(
    db: Session, data_inici: date, data_final: date, professor: str | None = None, hores: Collection[str] | None = None
) -> list[dict]:
    """Per a cada professor (per ordre alfabètic), les seves absències i les
    substitucions que ha fet. Amb `professor`, només aquell professor (el nom
    sencer, sense distingir majúscules ni comptar els espais dels extrems).
    Les absències i els serveis (absencies_i_serveis) i les substitucions
    fetes de tots els tipus (substitucions_fetes), com a l'informe de
    direcció. Amb `hores`, només les d'aquestes franges."""
    return detalls_professors(
        absencies_i_serveis(substitucions_reals(db, data_inici, data_final, hores)),
        substitucions_fetes(db, data_inici, data_final, hores),
        professor,
    )


def detalls_professors(
    absencies: list[FilaSubstitucio], fetes: list[FilaSubstitucio], professor: str | None = None
) -> list[dict]:
    """El mateix detall per a les rutes individuals, els informes i el lot."""
    per_absent = defaultdict(list)
    per_substitut = defaultdict(list)
    for s in absencies:
        if prof := nom_absent(s):
            per_absent[prof].append(s)
    for s in fetes:
        per_substitut[nom_substitut(s)].append(s)

    tots = sorted(set(per_absent.keys()) | set(per_substitut.keys()), key=ordre_alfabetic)
    if professor:
        professor = professor.strip().lower()
        tots = [p for p in tots if p.lower() == professor]

    return [
        {"nom": p, "absencies": per_absent.get(p, []), "substitucions_fetes": per_substitut.get(p, [])} for p in tots
    ]


def franges_de_l_horari(db: Session, institucio: str, data_inici: date, data_final: date) -> list[str]:
    """Les franges (hores) de l'horari a l'interval: la unió, pel nom i en
    l'ordre de cada horari, de les versions de l'XML vigents a l'interval
    (la de la data inicial i les que hi comencen)."""
    dates = [data_inici] + [
        v.data_inici
        for v in XMLVersionRepository.list_all(db)
        if v.data_inici and data_inici < v.data_inici <= data_final
    ]
    franges = []
    for data in dates:
        try:
            hores = Dia.del_centre(data, institucio).horari.hores
        except MissingXmlError:
            continue
        for hora in hores:
            hora = normalitzar_hora((hora or "").strip())
            if hora and hora not in franges:
                franges.append(hora)
    return franges


def en_ordre_de_franges(hores, franges: list[str]) -> list[str]:
    """Les `hores` en l'ordre de les `franges`; les que no hi són, al final
    per ordre de text."""
    return sorted(hores, key=lambda h: (franges.index(h), "") if h in franges else (len(franges), h))


# ===== El desplegable de substituts =====


def fetes_per_substitut(fetes: list[FilaSubstitucio]) -> tuple[Counter[tuple[str, int, str]], Counter[str]]:
    """(per franja, total): les substitucions fetes de cada substitut a cada
    franja de la setmana, amb clau (substitut, dia de la setmana 0-6, hora),
    i en total, amb clau el substitut."""
    per_franja: Counter[tuple[str, int, str]] = Counter()
    total: Counter[str] = Counter()
    for s in fetes:
        substitut = nom_substitut(s)
        per_franja[(substitut, data_de(s).weekday(), (s.hora or "").strip())] += 1
        total[substitut] += 1
    return per_franja, total


def fetes_del_curs_per_substitut(db: Session, data: date) -> tuple[Counter[tuple[str, int, str]], Counter[str]]:
    """El «(n/total)» del desplegable de substituts: les substitucions fetes
    (totes les files amb substitut) del curs de `data`, per franja i en total
    (fetes_per_substitut). Sense curs, de tot l'històric."""
    curs = CursRepository.get_for_date(db, data)
    inici = curs.data_inici if curs else None
    final = curs.data_fi if curs else None
    return fetes_per_substitut(RecomptesRepository.franges_amb_substitut_entre(db, inici, final))
