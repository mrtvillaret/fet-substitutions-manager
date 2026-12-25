"""Regles de l'«Ordre de guàrdies», sense BD: l'ordre de les activitats de
Prioritats, l'abreviatura proposada de cada una i la taula de la setmana.

A cada franja (dia i hora) hi surten els professors que tenen a l'horari una
activitat de Prioritats sense grup (com «disponible» a les substitucions), per
ordre de prioritat: la categoria (en l'ordre de Prioritats) i, dins, l'ordre
desat o, si no n'hi ha, el pes de més a menys i, amb el mateix pes, el nom; i
dins de cada activitat, els professors per ordre alfabètic. Les activitats de
categories inactives (no s'assignen soles, però es poden triar a mà) hi surten
marcades.

Per al superadmin, a més: el que tocava a cada nom a la franja (fetes i part de
la quota, substitucions.quota, de tot el curs i sense tallar) i, al final de
cada franja, els que aquest curs hi han substituït (o hi podien optar) amb una
activitat que ara no hi tenen. Tot es compta per professor i activitat: amb un
altre horari, el que es va fer amb l'activitat d'abans no passa a la d'ara."""

import re
import unicodedata
from dataclasses import dataclass, field
from fractions import Fraction

from noms import ordre_alfabetic
from substitucions.assignacio import pes_valid

# La categoria interna dels professors alliberats: no és una activitat de l'horari
ALLIBERAT = "alliberat"


# L'activitat de qui va substituir sense ser candidat a la franja ni tenir-hi res ara (triat a mà)
A_MA = ""


@dataclass(frozen=True)
class Activitat:
    nom: str
    categoria: str
    posicio_categoria: int
    activa: bool  # la categoria s'assigna automàticament
    pes: int


def _amb_les_posicions(activitats: list[Activitat], posicions: dict[str, int]) -> list[Activitat]:
    """`activitats` (per pes i nom) en l'ordre de `posicions`; una que no en té hi
    entra darrere de l'última que, per pes i nom, li va davant (si no n'hi ha cap, la primera)."""
    rang = {a.nom: i for i, a in enumerate(activitats)}
    ordre = sorted((a for a in activitats if a.nom in posicions), key=lambda a: posicions[a.nom])
    for nova in (a for a in activitats if a.nom not in posicions):
        davant = [i for i, a in enumerate(ordre) if rang[a.nom] < rang[nova.nom]]
        ordre.insert(davant[-1] + 1 if davant else 0, nova)
    return ordre


def ordre_de_les_activitats(categories, assignatures, posicions: dict[str, int] | None = None) -> list[Activitat]:
    """Les activitats de Prioritats en l'ordre de la taula. `categories`: les
    files de categoria ja ordenades; `assignatures`: les files d'activitat;
    `posicions`: l'ordre triat, que només compta dins de cada categoria."""
    ordre: list[Activitat] = []
    vistes: set[str] = set()
    for posicio, categoria in enumerate(categories):
        de_la_categoria = [
            Activitat(a.assignatura, categoria.nom, posicio, bool(categoria.activa), pes_valid(a.pes))
            for a in assignatures
            if a.categoria_id == categoria.id and a.assignatura and a.assignatura.lower() != ALLIBERAT
        ]
        per_pes = sorted(de_la_categoria, key=lambda a: (-a.pes, ordre_alfabetic(a.nom)))
        for activitat in _amb_les_posicions(per_pes, posicions or {}):
            if activitat.nom not in vistes:
                vistes.add(activitat.nom)
                ordre.append(activitat)
    return ordre


LLARGADA_ABREVIATURA = 12


def proposa(nom: str) -> str:
    """Les inicials de les paraules de la primera part; la resta (després de «-») es manté.
    «Guàrdia» → G · «Coord. Digital» → CD · «Guàrdia-IOC» → G-IOC"""
    parts = nom.split("-")
    paraules = [p for p in re.split(r"[^\w]+", parts[0]) if p]
    inicials = "".join(unicodedata.normalize("NFD", p)[0].upper() for p in paraules) or parts[0][:2].upper()
    return "-".join([inicials] + [p.strip() for p in parts[1:] if p.strip()])


def abreviatures_proposades(noms: list[str], hores: dict[str, int]) -> dict[str, str]:
    """La proposta de cada activitat. Si dues coincideixen, la curta és per a la que
    té més hores a la setmana; l'altra passa a les tres primeres lletres del nom."""
    abreviatures = {nom: proposa(nom) for nom in noms}
    vistes: set[str] = set()
    for nom in sorted(noms, key=lambda n: -hores.get(n, 0)):
        if abreviatures[nom] in vistes:
            base = re.sub(r"[^\w]", "", unicodedata.normalize("NFD", nom))
            abreviatures[nom] = base[:3].capitalize()
        vistes.add(abreviatures[nom])
    # Les proposades, també dins del límit que accepta la tria (abans, una de 21 caràcters
    # sortia al diàleg i després la mateixa API la rebutjava)
    return {nom: abreviatura[:LLARGADA_ABREVIATURA] for nom, abreviatura in abreviatures.items()}


def disponibles(horari, noms: set[str], tambe_amb_grup: bool = False) -> list[tuple[str, str, str, str]]:
    """(dia, hora, professor, activitat) de cada franja on un professor de l'horari
    té una de les activitats `noms` sense grup (com «disponible»); amb
    `tambe_amb_grup`, també amb grup (és a l'horari, p. ex. a Prioritats)."""
    return [
        (dia, hora, professor, activitat["assignatura"])
        for dia in horari.dies
        for hora in horari.hores
        for professor in horari.professors
        if (activitat := horari.get_activitat(dia, hora, professor) or {}).get("assignatura") in noms
        and (tambe_amb_grup or not activitat.get("grup"))
    ]


def hores_setmanals(horari, noms: set[str]) -> dict[str, int]:
    hores = dict.fromkeys(noms, 0)
    for *_franja, activitat in disponibles(horari, noms):
        hores[activitat] += 1
    return hores


@dataclass(frozen=True)
class Cella:
    professor: str
    abreviatura: str
    separa: bool  # comença una categoria nova dins de la franja
    manual: bool  # categoria inactiva
    nivell: int  # posició de la categoria (0 = la primera), fins a 5
    fetes: tuple[int, int] | None = None  # substitucions fetes aquest curs: (a la franja amb l'activitat, en total)
    tocava: tuple[int, Fraction] | None = None  # quota de la franja amb l'activitat: (fetes, part)
    ja_no_hi_es: bool = False  # hi va ser aquest curs amb una activitat que ara no hi té
    primer_ja_no: bool = False  # el primer d'aquests a la franja: porta l'etiqueta «Ja no hi són:»


@dataclass
class Taula:
    dies: list[str]
    blocs: list[tuple[str, list[list[Cella | None]]]]  # per hora, una fila per posició i una cel·la per dia
    llegenda: list[list[tuple[str, str, bool]]] = field(default_factory=list)  # per categoria: (abrev., nom, manual)


def taula(
    horari,
    activitats: list[Activitat],
    abreviatures: dict[str, str],
    professors: set[str],
    fetes=None,
    quota=None,
    anteriors: dict[tuple[int, str], set[tuple[str, str]]] | None = None,
) -> Taula:
    """La taula de la setmana amb les `activitats` triades (en aquest ordre) i els
    `professors` triats. Les hores i els dies, en l'ordre de l'horari; només els
    que tenen algú. `fetes`: ({(professor, dia de la setmana, hora, activitat): n},
    {professor: total}). `quota`: la SaldoQuota del curs, per activitat, per al que
    tocava. `anteriors`: per (dia de la setmana, hora), els (professor, activitat)
    del curs; els que ara no hi són s'afegeixen al final de la franja (fora dels
    professors de l'horari que no s'han triat), encara que l'horari ja no tingui
    ningú en aquella hora o aquell dia."""
    dia_setmana = {horari.get_dia_name(d): d for d in range(7)}
    posicio = {a.nom: i for i, a in enumerate(activitats)}
    per_nom = {a.nom: a for a in activitats}
    de_l_horari = set(horari.professors)
    franges: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for dia, hora, professor, nom in disponibles(horari, set(posicio) - {A_MA}):  # A_MA seria una hora buida
        if professor in professors:
            franges.setdefault((dia, hora), []).append((professor, nom))
    fora: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for (setmana, hora), parelles in (anteriors or {}).items():
        dia = horari.get_dia_name(setmana)
        ja_no = [
            (professor, nom)
            for professor, nom in parelles.difference(franges.get((dia, hora), []))
            if nom in posicio and (professor in professors or professor not in de_l_horari)
        ]
        if ja_no:
            fora[dia, hora] = sorted(ja_no, key=lambda x: (posicio[x[1]], ordre_alfabetic(x[0])))
            dia_setmana[dia] = setmana
    amb_algu = franges.keys() | fora.keys()
    dies = [d for d in dict.fromkeys([*horari.dies, *dia_setmana]) if any(d == dia for dia, _ in amb_algu)]
    hores = dict.fromkeys([*horari.hores, *sorted(h for _, h in amb_algu)])

    def cella(professor, nom, dia, hora, separa, ja_no_hi_es=False, primer_ja_no=False):
        activitat = per_nom[nom]
        setmana = dia_setmana.get(dia)
        clau = (setmana, hora, nom, professor)
        return Cella(
            professor,
            abreviatures[nom],
            separa,
            not activitat.activa,
            min(activitat.posicio_categoria, 5),
            (fetes[0][professor, setmana, hora, nom], fetes[1][professor]) if fetes else None,
            (quota.fetes.get(clau, 0), quota.parts.get(clau, Fraction(0))) if quota and nom != A_MA else None,
            ja_no_hi_es,
            primer_ja_no,
        )

    blocs = []
    for hora in [h for h in hores if any((d, h) in amb_algu for d in dies)]:
        per_dia = []
        for dia in dies:
            items = sorted(franges.get((dia, hora), []), key=lambda x: (posicio[x[1]], ordre_alfabetic(x[0])))
            cel_les, anterior = [], None
            for professor, nom in items:
                categoria = per_nom[nom].posicio_categoria
                cel_les.append(cella(professor, nom, dia, hora, anterior is not None and categoria != anterior))
                anterior = categoria
            cel_les += [
                cella(professor, nom, dia, hora, i == 0 and bool(cel_les), True, i == 0)
                for i, (professor, nom) in enumerate(fora.get((dia, hora), []))
            ]
            per_dia.append(cel_les)
        n = max(len(c) for c in per_dia)
        blocs.append((hora, [[c[i] if i < len(c) else None for c in per_dia] for i in range(n)]))
    amb_hores = {nom for items in (*franges.values(), *fora.values()) for _p, nom in items} - {A_MA}
    llegenda: list[list[tuple[str, str, bool]]] = []
    anterior = None
    for activitat in activitats:
        if activitat.nom not in amb_hores:
            continue
        if activitat.posicio_categoria != anterior:
            llegenda.append([])
            anterior = activitat.posicio_categoria
        llegenda[-1].append((abreviatures[activitat.nom], activitat.nom, not activitat.activa))
    return Taula(dies, blocs, llegenda)
