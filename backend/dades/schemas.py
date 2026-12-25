"""Esquemes d'entrada de les rutes de governança de dades."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from noms import SenseControls
from parametres import Data


class AnalisiPurgaRequest(BaseModel):
    data_inici: Data
    data_final: Data


class ExecutarPurgaRequest(AnalisiPurgaRequest):
    """Només s'esborra el que s'hi demana: sense `que` ni `versions`, 422."""

    que: list[Literal["substitucions", "vigilancies", "grups_alliberats", "baixes", "planificador"]]
    versions: list[int]  # versions de l'XML; les bloquejades s'ignoren
    confirmar: bool = False


class ReanomenaRequest(BaseModel):
    nom_actual: str
    nom_nou: Annotated[str, SenseControls]


class Interval(BaseModel):
    inici: date
    final: date


class FilesBd(BaseModel):
    substitucions: int
    vigilancies: int
    grups_alliberats: int
    baixes: int


class AbsenciaCobertaAPurgar(BaseModel):
    professor: str
    data_inici: date
    data_final: date
    s_esten_fora: bool


class UltimHorari(BaseModel):
    desat: str | None
    dates: list[date]
    s_esten_fora: bool


class PlanificadorAPurgar(BaseModel):
    dates_seleccionades: int
    ultim_horari: UltimHorari | None


class VersioXmlAPurgar(BaseModel):
    id: int
    path: str
    data_inici: date
    data_fi: date | None
    activa: bool
    s_esten_fora: bool
    bloquejat: bool


class AnalisiPurgaResponse(BaseModel):
    interval: Interval
    bd: FilesBd
    total_bd: int
    baixes: list[AbsenciaCobertaAPurgar]
    planificador: PlanificadorAPurgar
    xml_versions: list[VersioXmlAPurgar]


class PlanificadorPurgat(BaseModel):
    dates_tretes: int
    ultim_horari_esborrat: bool


class VersioXmlEsborrada(BaseModel):
    id: int
    data_inici: date
    data_fi: date | None


class PurgaResponse(BaseModel):
    interval: Interval
    planificador: PlanificadorPurgat
    bd: FilesBd
    total_bd: int
    xml_esborrats: list[VersioXmlEsborrada]
    docents_esborrats: list[str]  # els noms que ja no quedaven enlloc
    errors: list[str]


class RegistresDocent(BaseModel):
    nom: str
    registres: dict[str, int]  # files de cada lloc on surt el nom (dades.repositories.ON_SURT_EL_NOM)
    inici: date | None  # la primera i l'última data amb una absència, substitució o vigilància
    final: date | None


class DocentDeLaBd(RegistresDocent):
    horari: Literal["avui", "futur", "illegible"] | None  # per què no es pot tocar; None, sí que es pot
    des_de: date | None  # l'inici de l'horari futur
    horaris: list[date]  # els horaris desats que en porten el nom


class ProfessorsDeLaBdResponse(BaseModel):
    professors: list[DocentDeLaBd]


class EsborraDocentsRequest(BaseModel):
    noms: list[str] = Field(min_length=1)


class DocentsEsborratsResponse(BaseModel):
    docents: list[str]
    files: int  # tocades: esborrades o sense el nom


class FitxerSobrant(BaseModel):
    path: str
    data: date
    docents: int | None  # None si no es pot llegir


class RestesResponse(BaseModel):
    docents: list[str]
    fitxers: list[FitxerSobrant]


class EsborraRestesRequest(BaseModel):
    docents: list[str]
    fitxers: list[str]


class RestesEsborradesResponse(BaseModel):
    docents: int
    fitxers: int


class ReanomenaResponse(BaseModel):
    ok: bool
    counts: dict[str, int]  # files canviades de cada taula
    total: int
