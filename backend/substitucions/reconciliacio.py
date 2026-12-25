"""Reconciliació de substituts i encadenades després d’un canvi del dia."""

from collections.abc import Iterable
from datetime import date

from horari.domain import Dia
from prioritats.repositories import NoSubstituirRepository
from substitucions.assignacio import absents_a_hora, candidats_per_categoria, pes_de
from substitucions.domain import DiaEscolar, substituts_no_valids
from substitucions.encadenades import reconcilia_encadenades
from substitucions.repositories import QuotaCandidatRepository, SubstitucioRepository
from substitucions.visibilitat import motiu_per_amagar


def treu_substituts_no_valids(db, data: date, dia: Dia | None = None) -> list:
    """Buida les assignacions invàlides i les de files amagades.
    Retorna els avisos de les assignacions invàlides de files visibles.
    L'estat del dia es llegeix aquí, després dels canvis de qui la crida;
    `dia`, per fer servir un horari concret (p. ex. amb canvis pendents)."""
    estat = DiaEscolar(db, dia or Dia.del_centre(data, db.info.get("institucio")))
    no_substituir = NoSubstituirRepository.vigents_a(db, estat.data)
    amagades = {
        fila.id
        for fila in estat.files
        if (fila.substitut or fila.tipus_substitut)
        and motiu_per_amagar(fila, no_substituir, estat.alliberats.get(fila.hora, ()))
    }
    trets = substituts_no_valids(estat)
    for id_fila in sorted(amagades | {avis["id"] for avis in trets}):
        SubstitucioRepository.update(db, int(id_fila), {"substitut": "", "tipus_substitut": ""})
    reconcilia_encadenades(db, data)
    desa_candidats_quota(db, estat.dia)
    return [avis for avis in trets if avis["id"] not in amagades]


def candidats_quota(db, dia: Dia, hores: Iterable[str] | None = None) -> dict[str, list[tuple[str, str, int]]] | None:
    """Els candidats de la quota (substitucions.quota) de les `hores` del dia
    (per defecte, totes les que tenen alguna fila coberta o candidats desats),
    amb l'estat del dia: a cada hora amb alguna fila coberta, tots els
    disponibles de l'horari (també els que ja hi substitueixen) fora absents i
    vigilants d'examen, amb l'activitat i el pes d'avui; una hora sense cap fila
    coberta, cap. Sense horari, None."""
    estat = DiaEscolar(db, dia)
    if estat.horari is None:
        return None
    cobertes = {fila.hora for fila in estat.files if fila.substitut}
    if hores is None:
        hores = cobertes | QuotaCandidatRepository.hores_del_dia(db, estat.data)
    _, _, alliberats, _ = dia.gestors()
    per_hora: dict[str, list[tuple[str, str, int]]] = {}
    for hora in sorted(set(hores)):
        candidats: list[tuple[str, str, int]] = []
        if hora in cobertes:
            disponibles = alliberats.get_tots_disponibles(estat.nom_del_dia, hora, estat.grups.get(hora, set()))
            fora = absents_a_hora(estat.absents, hora) | estat.vigilants_per_hora.get(hora, set())
            vistos = set()
            for per_categoria in candidats_per_categoria(disponibles, fora).values():
                for professor, tipus, _ in per_categoria:
                    if professor not in vistos:
                        vistos.add(professor)
                        candidats.append((professor, tipus, pes_de(tipus)))
        per_hora[hora] = candidats
    return per_hora


def desa_candidats_quota(db, dia: Dia, hores: Iterable[str] | None = None) -> None:
    """Desa els candidats de la quota (`candidats_quota`) refets amb l'estat del
    dia després d'un canvi. Ho fa qualsevol camí que escriu un substitut o canvia
    el dia; un XML nou no toca els dies ja desats."""
    for hora, candidats in (candidats_quota(db, dia, hores) or {}).items():
        QuotaCandidatRepository.desa_hora(db, dia.data, hora, candidats)
