"""Schemas d'entrada i de sortida de les rutes de vigilàncies."""

from dataclasses import asdict
from typing import Literal, cast

from pydantic import BaseModel, ConfigDict, Field

from noms import NomNet
from parametres import Observacions
from vigilancies.files import FilaVigilancia


class VigilanciaRequest(BaseModel):
    hora: NomNet
    tipus: NomNet
    grups: str
    aula: NomNet
    vigilant: NomNet | None = ""
    comentaris: Observacions | None = ""
    nivell: str | None = None
    # L'id d'una fila de la mateixa hora: la nova va just a sota (el «+» de
    # cada fila, que la copia). Sense, va al final del bloc de la seva hora.
    despres_de: str | None = None


class EdicioVigilanciaRequest(BaseModel):
    """Només els camps que es canvien. Sense `force`, cal l'`updated_at` que es
    va llegir (409 si algú l'ha modificat mentrestant)."""

    hora: NomNet | None = None
    tipus: NomNet | None = None
    grups: str | None = None
    aula: NomNet | None = None
    vigilant: NomNet | None = None
    comentaris: Observacions | None = None
    nivell: str | None = None
    updated_at: str | None = None
    force: bool | None = False


class ConsultaDisponibles(BaseModel):
    vigilancia_id: str | None = None
    hora: NomNet
    tipus: NomNet | None = None
    grups: str | None = None
    aula: NomNet | None = None


# Una consulta per fila de la taula del dia i una per hora: amb molt de marge
MAX_CONSULTES_DISPONIBLES = 500


class DisponiblesEnBlocRequest(BaseModel):
    queries: list[ConsultaDisponibles] = Field(max_length=MAX_CONSULTES_DISPONIBLES)


class TitularHoraLliure(BaseModel):
    """Un titular que no s'ha posat perquè tenia l'hora lliure: ho decideix
    qui fa les vigilàncies."""

    vigilancia_id: str
    hora: str
    grups: str
    tipus: str
    titular: str


class AssignacioResponse(BaseModel):
    """Els textos dels avisos els munta el frontend amb aquests números."""

    assigned_count: int
    remaining_count: int
    sense_vigilancies: bool = False


class VigilanciaSenseTitular(BaseModel):
    """Una vigilància que la configuració d'exàmens no deixa definida.
    motiu: "cap_fila_grup" (l'assignatura té files, però cap per al grup) o
    "diversos_titulars" (s'ha assignat igualment; cal l'aula de cada professor
    a la configuració perquè quedi definit)."""

    vigilancia_id: str
    hora: str
    grups: str
    tipus: str
    motiu: str


class AssignacioTitularsResponse(AssignacioResponse):
    titulars_hora_lliure: list[TitularHoraLliure] = []
    vigilancies_sense_titular: list[VigilanciaSenseTitular] = []


class OrdreRequest(BaseModel):
    """L'ordre de les files d'una hora: els ids, de la primera a l'última."""

    hora: NomNet
    ids: list[str]


class OrdreManualResponse(BaseModel):
    ordre_manual: bool


class ActivitatHora(BaseModel):
    """El que diu l'horari d'un professor a una hora."""

    assignatura: str
    grup: str
    aula: str


class SubstitucioHora(BaseModel):
    professor_absent: str
    assignatura: str
    grup: str
    aula: str


class VigilanciaHora(BaseModel):
    id: str
    tipus: str
    grups: str
    aula: str


class AjudaVigilantResponse(BaseModel):
    """Tot el que té un professor a una hora, per a l'ajuda en passar per
    damunt del vigilant. `estat`: absencia_coberta, absent, alliberat,
    disponible, classe, lliure o fora_de_l_horari (no és a l'horari del dia)."""

    professor: str
    hora: str
    estat: str
    activitat: ActivitatHora | None = None
    tipus_absencia: str | None = None
    substitucions: list[SubstitucioHora]
    vigilancies_hora: list[VigilanciaHora]
    vigilancies_dia: int


class Afinitat(BaseModel):
    base: str  # un nivell
    ordre: list[str]  # els nivells més propers, per ordre


class AfinitatsResponse(BaseModel):
    afinitats: list[Afinitat]


class AfinitatsDesadesResponse(BaseModel):
    success: bool
    afinitats: list[Afinitat]


class AfinitatRequest(BaseModel):
    base: str
    ordre: list[str] = []


class AfinitatsRequest(BaseModel):
    afinitats: list[AfinitatRequest] = []


# ----------------------------------------------------------------- respostes


class ConfigVigilanciesResponse(BaseModel):
    """Nivells, grups, aules i assignatures de la configuració d'exàmens;
    professors i hores de l'horari del dia; tipus d'examen ja usats."""

    nivells: list[str]
    professors: list[str]
    hores: list[str]
    grups_per_nivell: dict[str, list[str]]
    aules: list[str]
    tipus_examens: list[str]
    tipus_per_nivell: dict[str, list[str]]


class ProfessorDisponible(BaseModel):
    """Un professor del desplegable de vigilants, amb el que fa a l'hora.
    `ordre_tipus`: 0 titular, 1 alliberat, 2 disponible, 3 classe, 4 lliure,
    5 absent, 6 de baixa."""

    value: str  # el nom
    estat: str  # ALLIBERAT, DISPONIBLE, CLASSE, LLIURE, ABSENT o DE BAIXA
    assignatura: str | None
    grup: str | None
    tipus_absencia: str | None  # codi intern, només si és ABSENT
    ordre_tipus: int
    categoria: int
    ja_assignat: bool  # vigilant d'una altra fila a la mateixa hora
    es_titular: bool
    substituint: bool  # fa una substitució a la mateixa hora


class DisponiblesEnBlocResponse(BaseModel):
    """{clau de la consulta (la consulta neta en JSON, vigilancies.services.Consulta.clau): professors}"""

    results: dict[str, list[ProfessorDisponible]]


class VigilanciaDelDia(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    db_id: int
    hora: str
    tipus: str
    grups: str
    aula: str
    vigilant: str
    comentaris: str
    nivell: str
    ordre: int | None
    updated_at: str | None


class VigilanciaCreada(BaseModel):
    id: str
    hora: str
    tipus: str
    grups: str
    aula: str
    vigilant: str
    comentaris: str
    nivell: str
    updated_at: str | None


class VigilanciaCreadaResponse(BaseModel):
    success: bool
    vigilancia: VigilanciaCreada


class VigilanciaEditadaResponse(BaseModel):
    success: bool
    updated_at: str | None


class SuccessResponse(BaseModel):
    success: bool


class NetejaResponse(BaseModel):
    success: bool
    cleared_count: int


class OrdenacioResponse(BaseModel):
    success: bool
    sorted_count: int


class ProblemaVigilancia(BaseModel):
    tipus: str
    gravetat: Literal["important", "avis", "informacio"]
    hora: str
    files: list[str]
    professor: str
    grup: str
    aula: str
    cobertura_efectiva: str | None
    missatge: str


def resposta_vigilancia(fila: FilaVigilancia) -> VigilanciaDelDia:
    """Un únic ID de BD al domini; dos camps històrics al contracte HTTP."""
    id_desat = cast(str, fila.id)  # Les files d'aquesta resposta vénen de la BD.
    return VigilanciaDelDia(**{**asdict(fila), "id": str(id_desat), "db_id": int(id_desat)})
