"""Resolució dels alliberaments del dia i dels períodes, sense consultes."""

from datetime import date

from grups.disponibilitat import activitats_de, clau_ocupat, clau_professor, ocupats_de


def resol_alliberats(result, horari, data: date, darrers, per_defecte):
    """Completa `result` ({hora: [claus]}, amb els grups i les activitats
    marcats) amb els professors alliberats de cada hora del dia."""
    dia = horari.get_dia_name(data.weekday())
    _per_canvis_d_estat(result, dia, darrers)
    _per_activitat(result, horari, dia)
    if per_defecte:
        _per_defecte(result, horari, dia, darrers, per_defecte)
    _treu_ocupats(result)
    return result


def _allibera(result, hora, professor: str) -> None:
    valors = result.setdefault(hora, [])
    clau = clau_professor(professor)
    if clau not in valors:
        valors.append(clau)


def _per_canvis_d_estat(result, dia, darrers) -> None:
    """Qui té un canvi d'estat «alliberat» aquell dia de la setmana."""
    for (_tipus, professor, dia_canvi, hora), canvi in darrers.items():
        if dia_canvi == dia and canvi.alliberat:
            _allibera(result, hora, professor)


def _per_activitat(result, horari, dia) -> None:
    """Qui fa, a l'hora, una activitat marcada com a alliberada."""
    for hora, valors in result.items():
        activitats = set(activitats_de(valors))
        if not activitats:
            continue
        for professor in horari.professors:
            act = horari.get_activitat(dia, hora, professor) or {}
            if (act.get("assignatura") or "") in activitats:
                _allibera(result, hora, professor)


def _per_defecte(result, horari, dia, darrers, per_defecte) -> None:
    """Activitats «alliberades fins que tinguin alumnes» (p.ex. Reforç): qui
    les fa sense grup està alliberat, tret de les franges marcades amb alumnes
    (un canvi d'estat no alliberat o una marca «ocupat» d'aquell dia)."""
    for hora in horari.hores:
        for professor in horari.professors:
            act = horari.get_activitat(dia, hora, professor) or {}
            if act.get("grup") or (act.get("assignatura") or "") not in per_defecte:
                continue
            canvi = darrers.get(("professor", professor, dia, hora))
            if canvi is not None and not canvi.alliberat:
                continue  # ja té alumnes
            if clau_ocupat(professor) in result.get(hora, []):
                continue  # aquell dia sí que té alumnes
            _allibera(result, hora, professor)


def _treu_ocupats(result) -> None:
    """Un professor marcat «ocupat» aquell dia no està alliberat, vingui d'on
    vingui l'alliberament (per defecte o per un canvi d'estat)."""
    for valors in result.values():
        for professor in ocupats_de(valors):
            clau = clau_professor(professor)
            while clau in valors:
                valors.remove(clau)
