"""
El saldo de la quota de substitucions: a cada franja (dia de la setmana i
hora) i categoria, el que li tocava a cada professor segons les vegades que hi
podia optar i el pes, menys les que ha fet.

Cada data i hora amb alguna substitució coberta té els seus candidats desats
(quota_candidats: tots els disponibles de l'hora, fora absents i vigilants
d'examen; reconciliacio.desa_candidats_quota, cada cop que canvia el dia). En llegir,
les k substitucions d'aquella data i hora cobertes per candidats d'una
categoria es reparteixen entre els candidats d'aquella categoria
(`repartiment`): aquesta és la **part**. Les **fetes** surten de les
substitucions. Saldo = parts − fetes.

Qui fa una substitució sense haver estat candidat (triat a mà) no toca cap
saldo. Una categoria que no ha cobert res aquella hora té k = 0: ningú no hi
acumula part.

Saldo inicial: els dies d'abans d'adoptar aquesta regla tenen els candidats
reconstruïts (scripts.quota_inicial), i la data del canvi és a la configuració
(CLAU_DATA_CANVI). Si és del curs del dia que es genera, el saldo dels dies
d'abans del canvi es talla a [−1, +1] i s'hi sumen, sense tallar, els del canvi
endavant.
"""

from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from datetime import date
from fractions import Fraction

from configuracio.repositories import ConfiguracioRepository
from prioritats.memoria import categoria_de_prioritat
from substitucions.repositories import QuotaCandidatRepository, SubstitucioRepository, interval_del_curs

# (dia de la setmana, hora, categoria —o activitat, amb `per_activitat`—, professor)
Clau = tuple[int | None, str, int | str, str]

CLAU_DATA_CANVI = "quota_data_canvi"


def repartiment(pesos: Sequence[int], k: int) -> list[Fraction]:
    """Les parts de k substitucions entre candidats amb aquests pesos:
    part_i = min(1, λ·pes_i), amb λ tal que la suma sigui min(k, n). S'omple per
    nivells: qui arriba a 1 s'hi queda i la resta es reparteix entre els altres."""
    parts = [Fraction(0)] * len(pesos)
    lliures = list(range(len(pesos)))
    restant = min(k, len(pesos))
    while restant and lliures:
        lam = Fraction(restant, sum(pesos[i] for i in lliures))
        saturats = [i for i in lliures if lam * pesos[i] >= 1]
        if not saturats:
            for i in lliures:
                parts[i] = lam * pesos[i]
            break
        for i in saturats:
            parts[i] = Fraction(1)
        restant -= len(saturats)
        lliures = [i for i in lliures if i not in saturats]
    return parts


class SaldoQuota:
    """Parts, fetes i última feta per franja, categoria i professor, sense el
    dia `data` (el que es genera: les seves tries es refan). Amb `canvi`, el
    saldo dels dies d'abans queda tallat a `inicial` i `parts` i `fetes` són
    només els del canvi endavant. `per_activitat`: les parts són les mateixes
    (es reparteixen per categoria), però s'apunten a l'activitat que tenia cadascú."""

    def __init__(
        self,
        data: date | None = None,
        candidats: Iterable[tuple[date, str, str, str, int]] = (),
        fetes: Iterable[tuple[date, str, str]] = (),
        canvi: date | None = None,
        per_activitat: bool = False,
    ):
        self.data = data
        self.per_activitat = per_activitat
        self.parts: dict[Clau, Fraction] = defaultdict(Fraction)
        self.fetes: Counter[Clau] = Counter()
        self.ultima: dict[Clau, date] = {}
        self.globals: dict[str, Fraction] = defaultdict(Fraction)
        self.inicial: dict[Clau, Fraction] = {}
        abans = SaldoQuota(data) if canvi else None  # els dies d'abans del canvi

        per_hora: dict[tuple[date, str], list[tuple[str, str, int]]] = defaultdict(list)
        for d, hora, professor, activitat, pes in candidats:
            if d != data:
                per_hora[d, hora].append((professor, activitat, pes))
        fetes_hora: dict[tuple[date, str], Counter[str]] = defaultdict(Counter)
        for d, hora, substitut in fetes:
            if (d, hora) in per_hora:
                fetes_hora[d, hora][substitut] += 1
        for (d, hora), membres in per_hora.items():
            desti = abans if canvi and abans and d < canvi else self
            desti.registra(d, hora, membres, fetes_hora[d, hora])
        for clau in abans.parts if abans else ():
            self.inicial[clau] = max(Fraction(-1), min(Fraction(1), abans.saldo(clau)))
            self.globals[clau[3]] += self.inicial[clau]
            if clau in abans.ultima:
                self.ultima[clau] = max(abans.ultima[clau], self.ultima.get(clau, abans.ultima[clau]))

    def registra(self, d: date, hora: str, candidats: list[tuple[str, str, int]], fetes: Counter[str]) -> None:
        """Una data i hora: les parts de cada categoria entre els seus candidats
        i les fetes de cadascun."""
        per_categoria: dict[int, list[tuple[str, str, int]]] = defaultdict(list)
        for professor, activitat, pes in candidats:
            per_categoria[categoria_de_prioritat(activitat)].append((professor, activitat, pes))
        for categoria, membres in per_categoria.items():
            k = sum(fetes[professor] for professor, *_ in membres)
            parts = repartiment([pes for *_, pes in membres], k)
            for (professor, activitat, _), part in zip(membres, parts, strict=True):
                clau = (d.weekday(), hora, activitat if self.per_activitat else categoria, professor)
                self.parts[clau] += part
                self.globals[professor] += part - fetes[professor]
                if fetes[professor]:
                    self.fetes[clau] += fetes[professor]
                    self.ultima[clau] = max(d, self.ultima.get(clau, d))

    def clau(self, hora: str, activitat: str, professor: str) -> Clau:
        """La franja del dia que es genera, per a aquest candidat."""
        return (self.data.weekday() if self.data else None, hora, categoria_de_prioritat(activitat), professor)

    def saldo(self, clau: Clau) -> Fraction:
        return self.inicial.get(clau, Fraction(0)) + self.parts.get(clau, Fraction(0)) - self.fetes.get(clau, 0)


def data_del_canvi(db, data: date) -> date | None:
    """La data d'adoptar la regla (CLAU_DATA_CANVI), si és del curs de `data`."""
    valor = ConfiguracioRepository.get(db, CLAU_DATA_CANVI)
    if not valor:
        return None
    canvi = date.fromisoformat(valor)
    inici, fi = interval_del_curs(db, data)
    return canvi if inici <= canvi and (fi is None or canvi <= fi) else None


def carrega_quota(db, data: date) -> SaldoQuota:
    """El saldo per generar `data`: candidats i fetes del seu curs, amb el tall
    dels dies d'abans del canvi."""
    return SaldoQuota(
        data,
        QuotaCandidatRepository.del_curs(db, data),
        SubstitucioRepository.fetes_del_curs(db, data),
        data_del_canvi(db, data),
    )
