"""Saldo inicial de la quota per oportunitats (substitucions.quota).

Reconstrueix els candidats de cada data i hora coberta del curs de la data del
canvi com si els hagués triat el motor (horari vigent aquell dia, absents i
vigilants; reconciliacio.candidats_quota), també els dies ja generats d'endavant,
i desa la data del canvi a la configuració (quota.CLAU_DATA_CANVI). En llegir,
el saldo dels dies d'abans del canvi es talla a [−1, +1].

    DATA_DIR=/ruta/dades python -m scripts.quota_inicial --recompte [--data AAAA-MM-DD]
    DATA_DIR=/ruta/dades python -m scripts.quota_inicial --aplica   [--data AAAA-MM-DD]

Sense --data, el canvi és avui. --aplica fa abans una còpia de cada BD
(<bd>.abans-quota-inicial-AAAAMMDD-HHMMSS); si el centre ja té una data del
canvi, no la toca. El recompte no escriu res. Tots dos modes escriuen una
línia per centre: les dates amb files, les dates sense horari, les hores amb
candidats, els candidats, els saldos (franja, categoria i professor) d'abans
del canvi, els que es tallarien per dalt (> 1) i per baix (< −1) i el |saldo|
màxim abans de tallar. Si falla, el tipus de l'error (sense camins ni dades);
si falta la taula dels candidats, que cal migrar primer.
"""

import argparse
import logging
import sys
from contextvars import copy_context
from datetime import date

from sqlalchemy.exc import OperationalError

import database
import rellotge
from config.context import fixa_institucio_peticio
from configuracio.repositories import ConfiguracioRepository
from horari.domain import Dia
from migracions.noms_nets import copia
from prioritats.memoria import carrega_prioritats
from substitucions.quota import CLAU_DATA_CANVI, SaldoQuota
from substitucions.reconciliacio import candidats_quota
from substitucions.repositories import QuotaCandidatRepository, SubstitucioRepository, interval_del_curs


def _processa_centre(centre: str, canvi: date, aplica: bool) -> str:
    fixa_institucio_peticio(centre)
    with database.get_data_db_session(centre, nomes_lectura=not aplica) as db:
        carrega_prioritats(db)
        inici, fi = interval_del_curs(db, canvi)
        dates = sorted(SubstitucioRepository.dates_entre(db, inici, fi or date.max))
        candidats = []
        sense_horari = 0
        for data in dates:
            per_hora = candidats_quota(db, Dia(data, centre))
            if per_hora is None:
                sense_horari += 1
                continue
            for hora, de_l_hora in per_hora.items():
                if aplica:
                    QuotaCandidatRepository.desa_hora(db, data, hora, de_l_hora)
                candidats += [(data, hora, *candidat) for candidat in de_l_hora]
        abans = SaldoQuota(
            None, [c for c in candidats if c[0] < canvi], SubstitucioRepository.fetes_del_curs(db, canvi)
        )
        if aplica:
            if not ConfiguracioRepository.get(db, CLAU_DATA_CANVI):
                ConfiguracioRepository.desa(
                    db, CLAU_DATA_CANVI, canvi.isoformat(), descripcio="Data d'adoptar la quota per oportunitats"
                )
            db.commit()
    saldos = [abans.saldo(clau) for clau in abans.parts]
    return (
        f"dates {len(dates)}, sense horari {sense_horari}, hores {len({(d, hora) for d, hora, *_ in candidats})}, "
        f"candidats {len(candidats)}, saldos d'abans del canvi {len(saldos)}, "
        f"tallats per dalt {sum(s > 1 for s in saldos)}, per baix {sum(s < -1 for s in saldos)}, "
        f"|saldo| màxim {float(max(map(abs, saldos), default=0)):.2f}"
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--recompte", action="store_true", help="només comptar (no escriu res)")
    mode.add_argument("--aplica", action="store_true", help="còpia de seguretat i desa")
    parser.add_argument("--data", type=date.fromisoformat, default=None, help="data del canvi (per defecte, avui)")
    args = parser.parse_args(argv)
    canvi = args.data or rellotge.avui()

    nivell_logs = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        centres = sorted(
            cami.parent.name
            for cami in database.DATA_BASE_DIR.glob("*/gestor.db")
            if cami.is_file() and not cami.parent.name.startswith("__")
        )
        for ordinal, centre in enumerate(centres, 1):
            try:
                if args.aplica:
                    copia(str(database.DATA_BASE_DIR / centre / "gestor.db"), "quota-inicial")
                print(f"centre {ordinal}: {copy_context().run(_processa_centre, centre, canvi, args.aplica)}")
            except Exception as error:
                print(
                    f"centre {ordinal}: error en processar la base de dades ({type(error).__name__}).", file=sys.stderr
                )
                if isinstance(error, OperationalError) and "no such table" in str(error.orig):
                    print("Falta alguna taula: cal migrar primer (scripts.migra_esquemes).", file=sys.stderr)
                return 1
    finally:
        logging.disable(nivell_logs)
    return 0


if __name__ == "__main__":
    sys.exit(main())
