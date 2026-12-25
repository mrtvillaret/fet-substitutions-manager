"""Errors propis dels recomptes i l'interval que accepten."""

from datetime import date

from errors_domini import NoValid


class IntervalNoValid(NoValid):
    pass


def valida_interval(data_inici: date, data_final: date) -> None:
    """L'interval dels recomptes (Estadístiques, informes i el que en desa la Configuració)."""
    if data_inici > data_final:
        raise IntervalNoValid("La data inicial ha de ser anterior o igual a la final", codi="interval_informe_invertit")
