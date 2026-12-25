"""
Models SQLAlchemy per a la base de dades SQLite
"""

from datetime import UTC, date, datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

import rellotge


class Base(DeclarativeBase):
    pass


def ara_utc() -> datetime:
    """Hora actual en UTC sense fus horari, com l'antic ara_utc()
    (obsolet des de Python 3.12). Es manté sense fus a propòsit: les dates ja
    desades i el format d'updated_at (que el frontend compara per detectar
    conflictes) han de continuar sent idèntics."""
    return rellotge.ara(UTC).replace(tzinfo=None)


class Nivell(Base):
    __tablename__ = "nivells"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    codi: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    nom: Mapped[str] = mapped_column(String, nullable=False)
    ordre: Mapped[int] = mapped_column(Integer, nullable=False)
    actiu: Mapped[bool | None] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc, onupdate=ara_utc)


class Assignatura(Base):
    __tablename__ = "assignatures"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nom: Mapped[str] = mapped_column(String, nullable=False)
    nivell_id: Mapped[int] = mapped_column(Integer, ForeignKey("nivells.id", ondelete="CASCADE"), nullable=False)
    ordre: Mapped[int | None] = mapped_column(Integer)
    activa: Mapped[bool | None] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc, onupdate=ara_utc)

    __table_args__ = (Index("idx_assignatura_nivell", "nom", "nivell_id", unique=True),)


class Grup(Base):
    __tablename__ = "grups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    codi: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    nom: Mapped[str] = mapped_column(String, nullable=False)
    nivell_id: Mapped[int] = mapped_column(Integer, ForeignKey("nivells.id", ondelete="CASCADE"), nullable=False)
    es_combinat: Mapped[bool | None] = mapped_column(Boolean, default=False)
    grups_components: Mapped[str | None] = mapped_column(Text)
    ordre: Mapped[int | None] = mapped_column(Integer)
    actiu: Mapped[bool | None] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc, onupdate=ara_utc)


class Aula(Base):
    __tablename__ = "aules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    codi: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    nom: Mapped[str] = mapped_column(String, nullable=False)
    tipus: Mapped[str | None] = mapped_column(String)
    capacitat: Mapped[int | None] = mapped_column(Integer)
    ordre: Mapped[int | None] = mapped_column(Integer)
    activa: Mapped[bool | None] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc, onupdate=ara_utc)


class Vigilancia(Base):
    __tablename__ = "vigilancies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    data: Mapped[date] = mapped_column()
    hora: Mapped[str] = mapped_column(String, nullable=False)
    tipus: Mapped[str] = mapped_column(String, nullable=False)
    grups: Mapped[str] = mapped_column(String, nullable=False)
    aula: Mapped[str] = mapped_column(String, nullable=False)
    vigilant: Mapped[str | None] = mapped_column(String)
    comentaris: Mapped[str | None] = mapped_column(Text)
    nivell: Mapped[str] = mapped_column(String, nullable=False)
    # Posició dins de la seva hora aquell dia (el mateix ordre per a la
    # pantalla i el PDF; veure vigilancies/services.py)
    ordre: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc, onupdate=ara_utc)

    __table_args__ = (
        Index("idx_vigilancies_data", "data"),
        Index("idx_vigilancies_data_nivell", "data", "nivell"),
        Index("idx_vigilancies_data_hora", "data", "hora"),
        Index("idx_vigilancies_vigilant", "vigilant"),
    )


class Substitucio(Base):
    __tablename__ = "substitucions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    data: Mapped[date] = mapped_column()
    hora: Mapped[str] = mapped_column(String, nullable=False)
    professor_absent: Mapped[str] = mapped_column(String, nullable=False)
    assignatura: Mapped[str | None] = mapped_column(String)
    grup: Mapped[str | None] = mapped_column(String)
    aula: Mapped[str | None] = mapped_column(String)
    substitut: Mapped[str | None] = mapped_column(String)
    tipus_substitut: Mapped[str | None] = mapped_column(String)
    tipus_absencia: Mapped[str | None] = mapped_column(String)
    comentaris: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc, onupdate=ara_utc)

    __table_args__ = (
        Index("idx_substitucions_data", "data"),
        Index("idx_substitucions_professor", "professor_absent"),
        Index("idx_substitucions_substitut", "substitut"),
    )


class GrupAlliberat(Base):
    __tablename__ = "grups_alliberats"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    data: Mapped[date] = mapped_column()
    hora: Mapped[str] = mapped_column(String, nullable=False)
    grups: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc, onupdate=ara_utc)

    __table_args__ = (
        Index("idx_grups_alliberats_data", "data"),
        Index("idx_grups_alliberats_data_hora", "data", "hora"),
    )


class AlliberamentPeriode(Base):
    """Canvi d'estat d'un alliberament que dura fins al canvi següent.

    Cada fila diu que, a partir de `des_de`, cada `dia_setmana` a l'`hora`
    indicada, el grup / professor / activitat (`tipus`, `clau`) queda alliberat
    o deixa de ser-ho. L'estat d'un dia concret és el del darrer canvi fet
    abans o el mateix dia.
    """

    __tablename__ = "alliberaments_periode"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tipus: Mapped[str] = mapped_column(String, nullable=False)  # grup | professor | activitat
    clau: Mapped[str] = mapped_column(String, nullable=False)  # nom del grup, professor o activitat
    dia_setmana: Mapped[str] = mapped_column(String, nullable=False)  # nom del dia segons l'XML (p.ex. "Dimarts")
    hora: Mapped[str] = mapped_column(String, nullable=False)
    des_de: Mapped[date] = mapped_column()
    alliberat: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc)

    __table_args__ = (
        Index("idx_alliberaments_periode_clau", "tipus", "clau"),
        Index("idx_alliberaments_periode_dia", "dia_setmana", "hora"),
    )


class Configuracio(Base):
    __tablename__ = "configuracio"

    clau: Mapped[str] = mapped_column(String, primary_key=True)
    valor: Mapped[str | None] = mapped_column(Text)
    tipus: Mapped[str | None] = mapped_column(String, default="string")
    descripcio: Mapped[str | None] = mapped_column(Text)
    updated_at = Column(DateTime, default=ara_utc, onupdate=ara_utc)

    __table_args__ = (Index("idx_configuracio_clau", "clau"),)


class XMLVersion(Base):
    """
    Històric de versions de l'XML d'horari per data.
    """

    __tablename__ = "xml_versions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    path: Mapped[str] = mapped_column(String)
    data_inici: Mapped[date] = mapped_column()
    data_fi: Mapped[date | None] = mapped_column()
    hash_contingut = Column(String)
    created_at = Column(DateTime, default=ara_utc)
    updated_at = Column(DateTime, default=ara_utc, onupdate=ara_utc)

    __table_args__ = (
        Index("idx_xml_versions_inici", "data_inici"),
        Index("idx_xml_versions_fi", "data_fi"),
    )


class Curs(Base):
    """
    Curs acadèmic: seqüència CONTÍGUA de períodes, com `xml_versions`.

    Només es defineix `data_inici`; `data_fi` la manté el sistema (= inici del curs
    següent − 1 dia), i l'últim curs queda obert (`data_fi = NULL`). Així tota data
    pertany exactament a un curs i no cal cap flag d'"actiu": el curs d'una data es
    resol amb `CursRepository.get_for_date()` (cursos/repositories.py), igual que la versió d'XML.
    """

    __tablename__ = "cursos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nom: Mapped[str] = mapped_column(String)  # p.ex. "2025-2026"
    data_inici: Mapped[date] = mapped_column()
    data_fi: Mapped[date | None] = mapped_column()  # derivada; NULL = últim curs (obert)
    created_at = Column(DateTime, default=ara_utc)
    updated_at = Column(DateTime, default=ara_utc, onupdate=ara_utc)

    __table_args__ = (Index("idx_cursos_data_inici", "data_inici"),)


class ConfiguracioExamen(Base):
    """
    Assignacions professor-titular per exàmens
    Relaciona: Assignatura → Grup → Professor Titular → Aula
    """

    __tablename__ = "configuracio_examens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assignatura: Mapped[str] = mapped_column(String, nullable=False)
    grup: Mapped[str] = mapped_column(String, nullable=False)
    titular: Mapped[str | None] = mapped_column(String, nullable=True)  # Pot estar buit
    aula: Mapped[str | None] = mapped_column(String, nullable=True)  # Pot estar buida
    ordre: Mapped[int | None] = mapped_column(Integer, default=0)  # Ordre dins de l'assignatura
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc, onupdate=ara_utc)

    __table_args__ = (
        Index("idx_config_examens_assignatura", "assignatura"),
        Index("idx_config_examens_grup", "grup"),
        Index("idx_config_examens_titular", "titular"),
    )


class OrdreGuardiesActivitat(Base):
    """L'«Ordre de guàrdies» del centre: per a cada activitat de Prioritats, si
    surt a la taula i amb quina abreviatura (els valors per defecte, que desa un
    admin). Una activitat que no hi és surt, amb l'abreviatura proposada; sense
    posició, va al lloc que li toca dins de la categoria per pes i nom."""

    __tablename__ = "ordre_guardies_activitats"

    activitat: Mapped[str] = mapped_column(String, primary_key=True)
    abreviatura: Mapped[str] = mapped_column(String, nullable=False)
    surt: Mapped[bool] = mapped_column(Boolean, nullable=False)
    posicio: Mapped[int | None] = mapped_column(Integer)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc, onupdate=ara_utc)


class OrdreGuardiesProfessor(Base):
    """L'«Ordre de guàrdies» del centre: si un professor surt a la taula (valor
    per defecte, que desa un admin). Un professor que no hi és surt."""

    __tablename__ = "ordre_guardies_professors"

    professor: Mapped[str] = mapped_column(String, primary_key=True)
    surt: Mapped[bool] = mapped_column(Boolean, nullable=False)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc, onupdate=ara_utc)


class QuotaCandidat(Base):
    """Qui podia cobrir una hora quan el motor hi va triar: tots els disponibles
    d'aquella data i hora (fora absents i vigilants d'examen), amb l'activitat
    i el pes d'aquell dia. La categoria es calcula en llegir; les fetes surten
    de les substitucions. Es refà a cada tria de la mateixa data i hora."""

    __tablename__ = "quota_candidats"

    data: Mapped[date] = mapped_column(primary_key=True)
    hora: Mapped[str] = mapped_column(String, primary_key=True)
    professor: Mapped[str] = mapped_column(String, primary_key=True)
    activitat: Mapped[str] = mapped_column(String, nullable=False)
    pes: Mapped[int] = mapped_column(Integer, nullable=False)


class PropostaDescartada(Base):
    """
    Recorda quines propostes d'importació (assignatura+grup+titular) l'usuari
    ha desmarcat expressament, perquè la propera vegada que s'obri el diàleg
    d'importació no es tornin a marcar soles (encara no existeixen a la
    configuració, però ja s'ha decidit que no es volen).
    """

    __tablename__ = "propostes_descartades"

    id = Column(Integer, primary_key=True, autoincrement=True)
    assignatura = Column(String, nullable=False)
    grup = Column(String, nullable=False)
    titular = Column(String, nullable=True)
    created_at = Column(DateTime, default=ara_utc)

    __table_args__ = (Index("idx_proposta_descartada", "assignatura", "grup", "titular", unique=True),)


class AbreviaturaGrup(Base):
    """
    Abreviatures per agrupar múltiples grups
    Ex: "1-ESO-A,1-ESO-B,1-ESO-C" → "1-ESO-ABC"
    """

    __tablename__ = "abreviatures_grups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    grups_originals: Mapped[str] = mapped_column(String, unique=True, nullable=False)  # "1-ESO-A,1-ESO-B,1-ESO-C"
    abreviatura: Mapped[str] = mapped_column(String, nullable=False)  # "1-ESO-ABC"
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc, onupdate=ara_utc)

    __table_args__ = (Index("idx_abreviatura", "abreviatura"),)


class GrupAmagat(Base):
    """
    Grups que el centre NO vol veure (p.ex. primària/infantil en un gestor de
    secundària). Una fila per grup amagat. Per defecte (taula buida) es mostren
    TOTS els grups detectats a l'XML.

    És una llista d'EXCLUSIÓ a propòsit: així res desapareix mai en silenci quan
    canvia l'XML (un grup nou surt sol; un grup amagat que ja no existeix,
    simplement no es filtra). No té res a veure amb els nivells (només exàmens).
    """

    __tablename__ = "grups_amagats"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    grup: Mapped[str] = mapped_column(String, unique=True, nullable=False)  # p.ex. "1A" o "I3A"
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc)


class Professor(Base):
    """
    Taula històrica de professors per evitar pèrdua de substitucions
    quan un professor desapareix del nou XML.
    """

    __tablename__ = "professors"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nom: Mapped[str] = mapped_column(String, unique=True)
    actiu: Mapped[bool | None] = mapped_column(Boolean, default=True)
    primera_aparicio: Mapped[date | None] = mapped_column()
    ultima_aparicio: Mapped[date | None] = mapped_column()
    created_at = Column(DateTime, default=ara_utc)
    updated_at = Column(DateTime, default=ara_utc, onupdate=ara_utc)

    __table_args__ = (
        Index("idx_professors_nom", "nom"),
        Index("idx_professors_actiu", "actiu"),
    )


class AbsenciaCoberta(Base):
    """
    Absència coberta (abans «baixa»): un professor absent que té un substitut
    extern a l'XML. Durant el període queda fora de tot (absencia_coberta/).
    La taula conserva el nom d'abans.
    """

    __tablename__ = "professors_baixa"

    id = Column(Integer, primary_key=True, autoincrement=True)
    professor = Column(String, nullable=False)
    data_inici: Mapped[date] = mapped_column()
    data_final: Mapped[date] = mapped_column()
    created_at = Column(DateTime, default=ara_utc)
    updated_at = Column(DateTime, default=ara_utc, onupdate=ara_utc)

    __table_args__ = (
        Index("idx_professor_baixa", "professor"),
        Index("idx_baixa_dates", "data_inici", "data_final"),
    )


class CategoriaPrioritat(Base):
    """
    Categories de prioritat per a substitucions
    Ordre més baix = més prioritat
    """

    __tablename__ = "categories_prioritat"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nom = Column(String, nullable=False)  # Nom descriptiu (opcional)
    ordre = Column(Integer, nullable=False, unique=True)
    activa = Column(Boolean, default=True)
    created_at = Column(DateTime, default=ara_utc)
    updated_at = Column(DateTime, default=ara_utc, onupdate=ara_utc)


class AssignaturaPrioritat(Base):
    """
    Assignatures dins de cada categoria amb el seu pes.
    Pes més alt = més substitucions (dins de la mateixa categoria): la quota
    divideix les aparicions pel pes (substitucions.assignacio.pes_de).
    """

    __tablename__ = "assignatures_prioritat"

    id = Column(Integer, primary_key=True, autoincrement=True)
    assignatura = Column(String, nullable=False)
    categoria_id = Column(Integer, ForeignKey("categories_prioritat.id", ondelete="CASCADE"), nullable=False)
    pes = Column(Integer, default=1)  # 1-10: més alt = més substitucions; nul, zero o negatiu: 1
    ordre = Column(Integer, default=0)  # Ordre dins de la categoria
    auto_assignada = Column(Boolean, default=False)  # S'assigna automàticament (ex: "alliberat")
    created_at = Column(DateTime, default=ara_utc)
    updated_at = Column(DateTime, default=ara_utc, onupdate=ara_utc)

    __table_args__ = (
        Index("idx_assignatura_prioritat", "assignatura"),
        Index("idx_assignatura_categoria", "categoria_id"),
    )


class NoSubstituir(Base):
    """
    Assignatures que NO necessiten substitució, amb vigència per dates
    Ex: "", "-x-", "Reforç", "alliberat", etc.

    Cada fila val de `vigent_des_de` a `vigent_fins_a` (tots dos inclosos;
    nul = sense límit). Treure una activitat posa `vigent_fins_a`; tornar-la
    a afegir crea una fila nova. Les files d'una mateixa activitat no se
    solapen (prioritats.services). Migració 0004.
    """

    __tablename__ = "no_substituir"

    id = Column(Integer, primary_key=True, autoincrement=True)
    assignatura = Column(String, nullable=False)
    vigent_des_de: Mapped[date | None] = mapped_column()
    vigent_fins_a: Mapped[date | None] = mapped_column()
    created_at = Column(DateTime, default=ara_utc)
    updated_at = Column(DateTime, default=ara_utc, onupdate=ara_utc)

    __table_args__ = (Index("idx_no_substituir_assignatura", "assignatura"),)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String, nullable=False)
    institucio: Mapped[str] = mapped_column(String, nullable=False)
    role: Mapped[str | None] = mapped_column(String, default="user")
    active: Mapped[bool | None] = mapped_column(Boolean, default=True)
    # Va dins del testimoni de sessió: augmentar-la invalida tots els
    # testimonis emesos abans (canvi de contrasenya, "tancar les altres sessions").
    versio_sessio: Mapped[int] = mapped_column(Integer, default=0, nullable=False, server_default="0")
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=ara_utc, onupdate=ara_utc)


class ExamRestriccio(Base):
    """
    Restriccions d'exàmens unificades.
    Cada restricció té el seu propi pes (0-100%):
    - 100% = obligatòria (hard constraint)
    - 0-99% = preferència amb diferent importància (soft constraint)
    """

    __tablename__ = "exam_restriccions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    tipus = Column(String, nullable=False)  # dia_fix, hora_fix, dies_diferents, mateix_slot, etc.
    clau = Column(String)  # Identificador (assignatura, nom grup, etc.)
    configuracio = Column(Text)  # JSON amb detalls
    pes = Column(Integer, default=100)  # 0-100% (100 = obligatori)
    activa = Column(Boolean, default=True)
    created_at = Column(DateTime, default=ara_utc)
    updated_at = Column(DateTime, default=ara_utc, onupdate=ara_utc)

    __table_args__ = (
        Index("idx_exam_restriccio_tipus", "tipus"),
        Index("idx_exam_restriccio_clau", "clau"),
    )


class ExamCostProfessor(Base):
    """
    Costos de professors per l'optimització d'horaris d'exàmens.

    - professor = NULL → cost global (aplica a tots)
    - professor = "Nom" → cost específic per aquest professor (override)

    Tipus disponibles:
    - substitucio: quan cal substitut perquè té classe
    - abans_jornada: quan ha de venir abans de la seva primera hora
    - despres_jornada: quan ha de quedar-se després de l'última hora
    - no_treballa_dia: quan ha de venir un dia que no treballa
    """

    __tablename__ = "exam_costos_professors"

    id = Column(Integer, primary_key=True, autoincrement=True)
    professor = Column(String, nullable=True)  # NULL = global, "Nom" = individual
    tipus = Column(String, nullable=False)  # substitucio, abans_jornada, despres_jornada, no_treballa_dia
    pes = Column(Integer, default=100)  # 0-100%
    created_at = Column(DateTime, default=ara_utc)
    updated_at = Column(DateTime, default=ara_utc, onupdate=ara_utc)

    __table_args__ = (
        Index("idx_exam_cost_professor", "professor"),
        Index("idx_exam_cost_tipus", "tipus"),
    )
