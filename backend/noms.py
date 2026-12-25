"""
Els noms de professors, assignatures (activitats) i aules: una sola regla.

- Identitat: un nom és el text sense espais al principi ni al final. Es
  normalitza en entrar (en llegir l'XML i en rebre dades de l'API), en un sol
  lloc: nom_net() i, per a l'API, el tipus NomNet. Així «Guàrdia», «Guàrdia »
  i « Guàrdia» són la mateixa activitat a tot arreu.
- El text buit és un nom vàlid: a «No substituir» representa les hores de
  l'XML sense cap activitat. Un nom fet només d'espais queda buit.
- L'ordre no és cosa del nom: és la posició a l'XML. Els espais del davant
  dels professors (que FET fa servir per ordenar-los per nivells) no formen
  part del nom; l'XML es desa tal com es puja i no es reescriu mai.
"""

import re
import unicodedata
from typing import Annotated

from pydantic import AfterValidator

from textos import nom_net


def _sense_accents(text: str) -> str:
    # NFKD i no NFD: també «ª» i «º» passen a «a» i «o», com a Intl.Collator('ca')
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def ordre_alfabetic(nom: str) -> tuple:
    """La clau per a les llistes que van per ordre alfabètic (no per la
    posició a l'XML): natural («Prof 6» abans de «Prof 10») i com en català,
    sense distingir majúscules i amb les lletres accentuades al lloc de la
    lletra sense accent («Àlex» abans d'«Andreu»). Com Intl.Collator('ca',
    {numeric: true}) al frontend. A igualtat, el nom tal com és. Només els trossos
    que \\d separa són números (isdecimal): «²» és un dígit per a isdigit(), però
    int() no el converteix."""
    trossos = [
        (0, int(t), "") if t.isdecimal() else (1, 0, _sense_accents(t).casefold())
        for t in re.split(r"(\d+)", nom or "")
        if t
    ]
    return trossos, nom or ""


def _nom_net_validador(valor):
    return nom_net(valor) if isinstance(valor, str) else valor


def neteja_noms(dades: dict, *claus: str) -> dict:
    """Una còpia de `dades` amb els camps `claus` nets (per als cossos de l'API
    que encara arriben com a diccionari en lloc d'un model amb NomNet)."""
    return {k: nom_net(v) if k in claus and isinstance(v, str) else v for k, v in dades.items()}


# Tipus per als camps i paràmetres de l'API que porten un nom de professor,
# assignatura o aula, o una hora: arriben sempre nets (a la BD no n'hi ha
# cap amb espais als extrems, i les lectures no els tornen a netejar).
#   p. ex. un camp `professor: NomNet` d'un BaseModel,
#   o un paràmetre de ruta `assignatura: NomNet`
NomNet = Annotated[str, AfterValidator(_nom_net_validador)]


def _sense_controls(valor):
    # Un caràcter de control (o un substitut Unicode sol) es perdia a l'ODT o donava un 500
    if isinstance(valor, str) and any(unicodedata.category(c) in ("Cc", "Cs") for c in valor):
        raise ValueError("Conté caràcters de control o no vàlids")
    return valor


# Per als camps de text que van a un document o al nom d'un professor (dins d'un Annotated)
SenseControls = AfterValidator(_sense_controls)
