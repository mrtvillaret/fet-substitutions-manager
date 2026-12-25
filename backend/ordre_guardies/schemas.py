"""Entrades i sortides de l'«Ordre de guàrdies»."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field

from noms import NomNet, SenseControls
from ordre_guardies.domain import LLARGADA_ABREVIATURA


class TriaActivitat(BaseModel):
    nom: NomNet
    abreviatura: Annotated[NomNet, Field(max_length=LLARGADA_ABREVIATURA), SenseControls]
    surt: bool


class TriaProfessor(BaseModel):
    nom: NomNet
    surt: bool


Orientacio = Literal["horitzontal", "vertical"]


class TriaRequest(BaseModel):
    activitats: list[TriaActivitat]  # dins de cada categoria, en aquest ordre
    professors: list[TriaProfessor]


Format = Literal["odt", "docx", "html"]


class ActivitatResponse(BaseModel):
    nom: str
    pes: int
    hores: int  # a la setmana, a l'horari de la data (sense grup)
    abreviatura: str
    proposada: str
    surt: bool


class CategoriaResponse(BaseModel):
    nom: str
    activa: bool
    activitats: list[ActivitatResponse]


class ProfessorResponse(BaseModel):
    nom: str
    surt: bool


class DialegResponse(BaseModel):
    categories: list[CategoriaResponse]
    professors: list[ProfessorResponse]
    amagades: int  # activitats de Prioritats sense cap hora a la setmana, que no hi són


class SuccessResponse(BaseModel):
    success: bool
