"""Refà dies_setmana.json: el nom de cada dia de la setmana en tots els idiomes de Babel.

Es desa generat perquè carregar tots els idiomes ocupa més de 100 MB de memòria.
Cal tornar-lo a executar només si una versió nova de Babel afegeix idiomes:

    venv/bin/python -m scripts.genera_dies
"""

import json

from babel import Locale, localedata

from textos import FITXER_DIES, nom_dia_normalitzat

# Si un nom vol dir dies diferents segons l'idioma («sabato»), manen aquests; si no hi és en cap, no es fa servir
PREFERITS = ("ca", "es", "en", "fr", "it")


def _noms(idioma: str, mida: str = "wide") -> set[tuple[str, int]]:
    dies = Locale.parse(idioma).days
    return {(nom_dia_normalitzat(dies[us][mida][i]), i) for us in ("format", "stand-alone") for i in range(7)}


def genera() -> list[list[str]]:
    sense_traduir = _noms("root")
    index_de = dict(nom for idioma in PREFERITS for nom in _noms(idioma) - sense_traduir)
    idiomes = localedata.locale_identifiers()
    vistos: dict[str, set[int]] = {}
    for idioma in idiomes:
        for nom, index in _noms(idioma) - sense_traduir:
            vistos.setdefault(nom, set()).add(index)
    # «Lun» és el nom sencer en algun idioma: amb «Lun, Mar, Mié…» es reconeixeria només el dilluns
    # i la resta quedaria sense classes; sense cap nom reconegut, els dies es llegeixen per ordre
    abreviatures = {nom.rstrip(".") for idioma in PREFERITS for nom, _ in _noms(idioma, "abbreviated")}
    for nom, indexs in vistos.items():
        if len(indexs) == 1 and nom not in abreviatures:
            index_de.setdefault(nom, min(indexs))
    return [sorted(nom for nom, index in index_de.items() if index == dia) for dia in range(7)]


if __name__ == "__main__":
    dies = genera()
    FITXER_DIES.write_text(json.dumps(dies, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{sum(map(len, dies))} noms desats a {FITXER_DIES.name}")
