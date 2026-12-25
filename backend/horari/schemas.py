"""Esquemes de les rutes de l'horari."""

from datetime import date
from typing import Literal

from pydantic import BaseModel

from dades.schemas import RegistresDocent


class ConfigResponse(BaseModel):
    data_actual: date
    horari_carregat: bool
    num_professors: int
    num_hores: int
    xml_missing: bool | None = False


class XMLVersionUpdate(BaseModel):
    # Es valida a la ruta un cop trobada la versió. El text buit equival a ometre-la.
    data_inici: str | None = None


class ProfessorsResponse(BaseModel):
    professors: list[str]
    xml_missing: bool | None = None


class HoresResponse(BaseModel):
    hores: list[str]
    xml_missing: bool | None = None


class ProfessorDeLXml(BaseModel):
    nom: str
    nom_cru: str  # tal com és a l'XML (els espais del davant ordenen per nivells a FET)


class DocentFutur(ProfessorDeLXml):
    des_de: date  # l'inici del primer horari on surt


class TotsElsProfessorsResponse(BaseModel):
    professors: list[str]
    professors_ordenats: list[ProfessorDeLXml] | None = None
    professors_futurs: list[DocentFutur] | None = None
    total: int
    xml_missing: bool | None = None


class AbsenciaCobertaDelDia(BaseModel):
    professor: str
    data_final: date | None


class ProfessorsDelDiaResponse(BaseModel):
    professors: list[str]
    total: int
    absencies_cobertes: list[AbsenciaCobertaDelDia] | None = None
    xml_missing: bool | None = None


class GrupsResponse(BaseModel):
    grups_raw: list[str]
    grups: list[str]
    total_raw: int
    total_abreviats: int
    xml_data_inici: date | None = None
    xml_missing: bool | None = None


class AssignaturesResponse(BaseModel):
    assignatures: list[str]
    total: int
    te_buits: bool | None = None
    amb_grup: list[str] | None = None
    xml_data_inici: date | None = None
    xml_missing: bool | None = None


class AvisXml(BaseModel):
    data: str
    hora: str
    professor: str
    motiu: str | None = None
    grup: str | None = None
    tipus: str | None = None
    missatge: str | None = None


class RecomptesAvisosXml(BaseModel):
    dies: int
    substitucions: int
    vigilancies: int


class AbsenciaATancar(BaseModel):
    """Una absència coberta d'un professor que no és a l'XML nou: es proposa acabar-la el dia abans de la vigència."""

    id: int
    professor: str
    data_final: date
    data_final_nova: date


class AbsenciaForaDeLHorari(BaseModel):
    """Una que comença el dia de la vigència o després: no es pot tancar, només se n'avisa."""

    professor: str
    data_inici: date
    data_final: date


class ActivitatDiferencia(BaseModel):
    assignatura: str
    grup: str
    aula: str


class DiferenciaHorari(BaseModel):
    """Un canvi (horari/diferencies.py): `canvi` és professor_afegit,
    professor_retirat, dia_afegit, dia_tret, hora_afegida, hora_treta,
    activitat_nova, activitat_treta o activitat_canviada."""

    dia: str
    hora: str
    professor: str
    canvi: str
    abans: ActivitatDiferencia | None = None
    despres: ActivitatDiferencia | None = None


class VersioAnterior(BaseModel):
    id: int
    data_inici: date


class DiferenciesXml(BaseModel):
    """Què canvia respecte de la versió substituïda: els recomptes (total i
    per tipus) i les primeres files (la resta, al CSV de la versió)."""

    anterior: VersioAnterior
    recomptes: dict[str, int]
    primeres: list[DiferenciaHorari]


class XmlPujatResponse(BaseModel):
    success: bool
    filename: str
    path: str
    # identic_actual (cap versió nova), identic_anterior (s'ha creat la inicial) o nou; el text, la pantalla
    resultat: Literal["identic_actual", "identic_anterior", "nou"]
    versio_id: int | None = None
    # Només amb una versió nova que en substitueix una altra
    diferencies: DiferenciesXml | None = None
    # La versió és desada però no s'ha pogut comparar amb l'anterior (p. ex. en falta el fitxer)
    diferencies_no_comparades: bool = False
    data_inici: date | None = None  # no hi és si l'XML és idèntic i no s'ha creat cap versió
    vigent_avui: bool | None = None
    avisos: list[AvisXml]
    recomptes: RecomptesAvisosXml
    # Només amb una versió nova i si n'hi ha alguna (absencia_coberta.services.de_fora_de_l_horari)
    absencies_a_tancar: list[AbsenciaATancar] = []
    absencies_fora_de_l_horari: list[AbsenciaForaDeLHorari] = []
    # Els que el centre no havia tingut mai: es pregunta quins han de sortir al gestor
    docents_nous: list[ProfessorDeLXml] = []


class VersioXml(BaseModel):
    id: int
    path: str
    data_inici: date
    data_fi: date | None
    hash_contingut: str | None
    anterior_id: int | None = None  # la versió que substitueix (sense: la primera)


class VersionsXmlResponse(BaseModel):
    versions: list[VersioXml]


class DocentsDeLaVersioResponse(BaseModel):
    docents: list[RegistresDocent]


class SuccessResponse(BaseModel):
    success: bool
