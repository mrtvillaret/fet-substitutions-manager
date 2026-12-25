"""La fila de vigilància llegida de persistència, independent de l'ORM."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class FilaVigilancia:
    """Instantània immutable; l'ordre i les assignacions es desen a l'ORM.

    L’id és el de BD en text, també per conservar els empats del motor.
    Un vigilant o uns comentaris NULL a la taula són "" (la lectura diària
    i la projecció dels recomptes).
    """

    id: str | None = None
    hora: str = ""
    tipus: str = ""
    grups: str = ""
    aula: str = ""
    vigilant: str = ""
    comentaris: str = ""
    nivell: str = ""
    ordre: int | None = None
    updated_at: str | None = None
    data: date | None = None
