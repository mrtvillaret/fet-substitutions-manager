"""Schemas d'entrada i de sortida de les rutes de substitucions."""

from datetime import date
from typing import Annotated, cast

from fastapi import HTTPException
from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from noms import NomNet
from parametres import DataResposta, Observacions
from substitucions.files import ORDRES, FilaSubstitucio


class SubstitucioResponse(BaseModel):
    id: str
    hora: str
    professor_absent: str
    assignatura: str
    grup: str
    aula: str | None = None
    substitut: str | None
    comentaris: str | None = None
    estat: str
    tipus_absencia: str | None = None
    updated_at: str | None = None


class SubstitucioUpdate(BaseModel):
    id: str | None = None
    substitut: NomNet | None = None
    comentaris: Observacions | None = None
    updated_at: str | None = None
    force: bool | None = False
    # Si el substitut ja fa una altra substitució a la mateixa hora: treure'l
    # d'aquella (queda pendent) i posar-lo en aquesta
    moure: bool | None = False


class ActualitzarAbsenciesRequest(BaseModel):
    hores_absencia: list[NomNet] | None = None
    hores_servei: list[NomNet] | None = None
    updated_at_map: dict[str, str | None] | None = None
    force: bool | None = False


def _comprova_ordre(valor):
    if valor not in ORDRES:
        raise HTTPException(status_code=400, detail="Ordre de les substitucions desconegut")
    return valor


# L'ordre de les substitucions dins de cada hora («curs» o «professor»),
# el mateix a la pantalla i al PDF; conserva l'error 400 actual.
OrdreSubstitucions = Annotated[str, AfterValidator(_comprova_ordre)]


# Sortides


class PendentSubstitucioResponse(BaseModel):
    professor: str
    hora: str
    assignatura: str
    grup: str
    tipus: str


class AvisSubstitucions(BaseModel):
    """Un avís de la generació o la reassignació: el text, a la pantalla."""

    codi: str  # cobertures_vigilants_fallides | absents_fora_de_l_horari
    params: dict = Field(default_factory=dict)


class GeneracioSubstitucionsResponse(BaseModel):
    success: bool
    nom_del_dia: str  # el nom del dia a l'XML (una dada, no es tradueix)
    total: int
    assignades: int
    pendents: int
    pendents_detall: list[PendentSubstitucioResponse]
    regenerar_tot: bool
    avisos: list[AvisSubstitucions] = Field(default_factory=list)


class SubstitutTretResponse(BaseModel):
    id: str
    hora: str
    professor_absent: str
    assignatura: str
    grup: str
    substitut: str
    motiu: str
    data: DataResposta
    classe_assignatura: str | None = None
    classe_grup: str | None = None


class ActualitzacioAbsenciesResponse(BaseModel):
    success: bool
    substituts_trets: list[SubstitutTretResponse]
    hores_afegides: int
    hores_eliminades: int
    hores_totals: int
    vigilancies_desassignades: int


class FilaAlliberadaResponse(BaseModel):
    hora: str
    professor_absent: str
    assignatura: str
    grup: str


class EncadenadesResponse(BaseModel):
    creades: int
    esborrades: int


class ActualitzacioSubstitutResponse(BaseModel):
    success: bool
    updated_at: str | None
    alliberades: list[FilaAlliberadaResponse]
    encadenades: EncadenadesResponse


class CanviSubstitutResponse(BaseModel):
    hora: str
    professor_absent: str
    assignatura: str
    grup: str
    abans: str
    despres: str


class ReassignacioSubstitucionsResponse(BaseModel):
    success: bool
    cleared: int
    changes: list[CanviSubstitutResponse]
    avisos: list[AvisSubstitucions] = Field(default_factory=list)


class HoresProfessorResponse(BaseModel):
    hores_amb_classe: list[str]
    hores_al_centre: list[str]


class ProfessorDisponibleResponse(BaseModel):
    professor: str
    tipus: str
    detall: str
    emoji: str  # del tipus d'activitat (config/constants.PROFESSOR_TYPE_EMOJIS)
    categoria: int
    # Què el fa no disponible (poden coincidir; el color, el primer: absent,
    # de baixa, vigila, ja substitueix): el frontend (src/opcionsDisponibles.js)
    absent: bool
    de_baixa: bool
    ocupat_vigilancia: bool
    ja_assignat: bool
    fetes_franja: int  # substitucions fetes del curs a aquesta franja de la setmana
    fetes_total: int  # i en total


class DisponiblesResponse(BaseModel):
    disponibles: list[ProfessorDisponibleResponse]


class DisponiblesEnBlocRequest(BaseModel):
    hores: list[NomNet]


class DisponiblesEnBlocResponse(BaseModel):
    results: dict[str, DisponiblesResponse]


def resposta_substitucio(sub: FilaSubstitucio) -> SubstitucioResponse:
    # El repositori diari retorna l'ID en text i normalitza els camps buits.
    return SubstitucioResponse(
        id=cast(str, sub.id),
        hora=sub.hora,
        professor_absent=sub.professor_absent,
        assignatura=cast(str, sub.assignatura),
        grup=cast(str, sub.grup),
        aula=sub.aula,
        substitut=sub.substitut,
        comentaris=sub.comentaris,
        estat="assignada" if sub.substitut else "pendent",
        tipus_absencia=sub.tipus_absencia,
        updated_at=sub.updated_at,
    )


class FilaDesadaResponse(BaseModel):
    """La mateixa fila completa que es retornava en un conflicte optimista."""

    model_config = ConfigDict(from_attributes=True)
    id: str
    data: date
    hora: str
    professor_absent: str
    assignatura: str
    grup: str
    aula: str
    substitut: str
    tipus_substitut: str
    tipus_absencia: str
    comentaris: str
    updated_at: str | None


def resposta_conflicte(files: FilaSubstitucio | list[FilaSubstitucio]):
    if isinstance(files, list):
        return [FilaDesadaResponse.model_validate(f).model_dump(mode="json") for f in files]
    return FilaDesadaResponse.model_validate(files).model_dump(mode="json")
