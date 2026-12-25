"""
De l'«últim professor» (tallava la llista de l'XML per un nom) a la llista de
docents que no surten al gestor (configuracio, clau `docents_fora`).

En són els que quedaven després de l'«últim professor» en alguna versió de
l'horari i no surten abans en cap: si algú ha estat a banda i banda, es queda
al gestor. La clau antiga s'esborra. Sense clau antiga no fa res, i si la
llista nova ja s'ha desat des de la pantalla, es respecta.

No escriu cap nom: només recomptes. Les BD es diuen «bd 1, 2...».

Ús, des de backend/, amb el backend aturat:
    venv/bin/python -m migracions.docents_fora --recompte <gestor.db> [<gestor.db>...]
    venv/bin/python -m migracions.docents_fora --aplica   <gestor.db> [<gestor.db>...]

--aplica fa abans una còpia de cada BD (<bd>.abans-docents-fora-AAAAMMDD-HHMMSS).
"""

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from horari.lector import GestorHorariWeb
from migracions.noms_nets import copia
from textos import nom_net

CLAU_ANTIGA = "ultim_professor_subs"


def docents_fora(bd: sqlite3.Connection, carpeta: Path) -> tuple[list[str], dict[str, int]]:
    """Els docents que passen a la llista, i els recomptes."""
    fila = bd.execute("SELECT valor FROM configuracio WHERE clau = ?", (CLAU_ANTIGA,)).fetchone()
    ultim = nom_net(fila[0]) if fila and fila[0] else ""
    camins = [c for (c,) in bd.execute("SELECT path FROM xml_versions")] or [
        c for (c,) in bd.execute("SELECT valor FROM configuracio WHERE clau = 'xml_horari_path'") if c
    ]
    # Només els de la carpeta del centre (com `horari.context.cami_del_centre`): en BD antigues hi pot haver qualsevol ruta
    fitxers = [f for c in camins if (f := (carpeta / c).resolve()).is_relative_to(carpeta.resolve()) and f.exists()]
    horaris = [GestorHorariWeb(str(f)).tots_professors for f in fitxers]
    dins: set[str] = set()
    fora: set[str] = set()
    for tots in horaris:
        # Sense el nom, l'horari es llegia sencer: no diu qui és fora
        if ultim in tots:
            tall = tots.index(ultim) + 1
            dins |= set(tots[:tall])
            fora |= set(tots[tall:])
    return sorted(fora - dins), {
        "horaris": len(horaris),
        "sense fitxer": len(camins) - len(horaris),
        "fora": len(fora - dins),
        "a banda i banda": len(fora & dins),
    }


def migra(cami: Path, aplica: bool) -> dict[str, int]:
    with closing(sqlite3.connect(cami if aplica else f"file:{cami}?mode=ro", uri=not aplica)) as bd:
        llista, recompte = docents_fora(bd, cami.parent)
        if not aplica or not bd.execute("SELECT 1 FROM configuracio WHERE clau = ?", (CLAU_ANTIGA,)).fetchone():
            return recompte
        copia(str(cami), "docents-fora")
        with bd:
            bd.execute("DELETE FROM configuracio WHERE clau = ?", (CLAU_ANTIGA,))
            bd.execute(
                "INSERT INTO configuracio (clau, valor, tipus, descripcio) VALUES ('docents_fora', ?, 'json', ?)"
                " ON CONFLICT (clau) DO NOTHING",
                (json.dumps(llista, ensure_ascii=False), "Docents de l'horari que no surten al gestor"),
            )
        return recompte


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").strip().splitlines()[0])
    accio = parser.add_mutually_exclusive_group(required=True)
    accio.add_argument("--recompte", action="store_true")
    accio.add_argument("--aplica", action="store_true")
    parser.add_argument("bds", nargs="+", type=Path)
    args = parser.parse_args()
    for i, cami in enumerate(args.bds, 1):
        print(f"bd {i}:", ", ".join(f"{clau} {n}" for clau, n in migra(cami, args.aplica).items()))


if __name__ == "__main__":
    main()
