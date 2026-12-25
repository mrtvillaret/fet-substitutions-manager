"""Valida els paràmetres comuns de les rutes.

`Data` i `DataTextual` converteixen les dates de l’API en `date`, amb el 400
històric per als textos invàlids. `DataTextual` conserva el 422 quan el cos
no porta text. `DataResposta` conserva l’esquema de sortida de tipus string.
"""

from datetime import date, datetime
from typing import Annotated

from fastapi import Depends, HTTPException, Path, Query
from pydantic import BeforeValidator, Field, WithJsonSchema
from pydantic_core import PydanticCustomError

from textos import normalitzar_hora

# Les dates que accepta l'API. Fora d'aquí, els càlculs que avancen o recorren
# dies (l'endemà, el dia abans, un interval) arribaven al límit de `date` i
# donaven un 500. El 2000 hi és: la versió inicial de l'horari comença l'1/1/2000.
DATA_MINIMA, DATA_MAXIMA = date(2000, 1, 1), date(2099, 12, 31)


def data_iso(valor: object) -> date:
    """La data AAAA-MM-DD d'una petició, del 2000 al 2099; si no, error 400."""
    try:
        if isinstance(valor, str):
            return _dins_del_rang(datetime.strptime(valor, "%Y-%m-%d").date())
    except ValueError:
        pass
    raise HTTPException(status_code=400, detail="Format de data invàlid. Usa YYYY-MM-DD")


def _dins_del_rang(data: date) -> date:
    if not DATA_MINIMA <= data <= DATA_MAXIMA:
        raise ValueError
    return data


def _comprova_data(valor: object) -> date | None:
    # El nul obligatori el valida Pydantic. Un datetime ha de passar pel
    # mateix rebuig que un text amb hora.
    if valor is None:
        return valor
    return data_iso(valor.isoformat() if type(valor) is date else valor)


Data = Annotated[date, BeforeValidator(_comprova_data, json_schema_input_type=str)]


def _exigeix_text_de_data(valor: object) -> object:
    if not isinstance(valor, str) and type(valor) is not date:
        raise PydanticCustomError("string_type", "Input should be a valid string")
    return valor


# Cossos JSON que tenen un 422 de camp textual per a valors d'altres tipus.
DataTextual = Annotated[Data, BeforeValidator(_exigeix_text_de_data, json_schema_input_type=str)]

# Dates de respostes que ja es declaraven com a cadenes a l'OpenAPI.
DataResposta = Annotated[date, WithJsonSchema({"type": "string"}, mode="serialization")]


# L'id d'una fila al camí, dins del rang d'un enter de SQLite (64 bits): si no,
# la consulta fallava amb un 500
IdFila = Annotated[int, Path(ge=1, le=2**63 - 1)]


# Les observacions de substitucions i vigilàncies (els PDF les imprimeixen sense partir la fila: amb 619
# caràcters ja no hi cabien, i el màxim real és de 180). La pantalla no en deixa escriure més.
LLARGADA_OBSERVACIONS = 500
Observacions = Annotated[str, Field(max_length=LLARGADA_OBSERVACIONS)]


# Sostre de les llistes de dates d'una petició: un any sencer. Cap pantalla
# n'envia tantes; sense sostre, una llista enorme ocuparia el servidor.
MAX_DATES = 366


def hores_triades(
    hores: list[str] | None = Query(None),
    hores_bracket: list[str] | None = Query(None, alias="hores[]"),
) -> frozenset[str] | None:
    """El filtre per hores d'Estadístiques i dels informes: les franges de
    l'horari triades (`hores=08:00&hores=PATI`, o `hores[]=` com les envia
    axios). Sense cap, totes."""
    triades = {normalitzar_hora(h.strip()) for h in [*(hores or []), *(hores_bracket or [])] if h and h.strip()}
    return frozenset(triades) or None


#   def ruta(hores: HoresTriades) -> frozenset de franges, o None (totes)
HoresTriades = Annotated[frozenset[str] | None, Depends(hores_triades)]


def nivells_triats(
    nivells: list[str] | None = Query(None),
    nivells_bracket: list[str] | None = Query(None, alias="nivells[]"),
) -> list[str] | None:
    """Els nivells triats als PDF de vigilàncies, un paràmetre per nivell
    (`nivells=A&nivells=B`, o `nivells[]=` com els envia axios): un nivell pot
    portar comes. Sense el paràmetre, None."""
    if nivells is None and nivells_bracket is None:
        return None
    return [n.strip() for n in [*(nivells or []), *(nivells_bracket or [])] if n.strip()]


#   def ruta(nivells: NivellsTriats) -> llista (buida: tots) o None (sense el paràmetre)
NivellsTriats = Annotated[list[str] | None, Depends(nivells_triats)]
