"""Consultes de la governança de dades: el que hi ha i s'esborra d'un interval
de dates, i els noms dels professors a totes les taules on surten.

Els repositoris no fan commit: el fa qui crida, un cop per operació."""

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import and_, exists, func
from sqlalchemy.orm import Query, Session

from configuracio.repositories import ConfiguracioRepository
from models import (
    AbsenciaCoberta,
    AlliberamentPeriode,
    Configuracio,
    ConfiguracioExamen,
    ExamCostProfessor,
    ExamRestriccio,
    GrupAlliberat,
    OrdreGuardiesProfessor,
    Professor,
    PropostaDescartada,
    QuotaCandidat,
    Substitucio,
    Vigilancia,
    XMLVersion,
)
from ordre_curs import natural

CLAU_ULTIM_HORARI = "scheduler_ultim_resultat"  # l'últim horari del planificador, amb els noms dins del JSON


@dataclass(frozen=True)
class Lloc:
    """Una columna on surt el nom d'un professor. En esborrar-lo, la fila se'n va
    (`amb_la_fila`) o es queda sense el nom (i sense les `amb_el_nom`)."""

    columna: Any
    condicions: tuple[Any, ...] = ()
    amb_la_fila: bool = True
    amb_el_nom: tuple[Any, ...] = ()
    en_json: bool = False  # el nom, desat com a text JSON

    @property
    def nom(self) -> Any:
        return func.json_extract(self.columna, "$") if self.en_json else self.columna

    def files(self, db: Session, noms: Iterable[str]) -> Query:
        valors = [json.dumps(nom, ensure_ascii=False) if self.en_json else nom for nom in noms]
        return db.query(self.columna.class_).filter(*self.condicions, self.columna.in_(valors))


ON_SURT_EL_NOM: dict[str, Lloc] = {
    "substitucions_absent": Lloc(Substitucio.professor_absent),
    "substitucions_substitut": Lloc(
        Substitucio.substitut, amb_la_fila=False, amb_el_nom=(Substitucio.tipus_substitut,)
    ),
    "vigilancies": Lloc(Vigilancia.vigilant, amb_la_fila=False),
    "baixes": Lloc(AbsenciaCoberta.professor),
    "costos_examens": Lloc(ExamCostProfessor.professor),
    "examens_titular": Lloc(ConfiguracioExamen.titular, amb_la_fila=False),
    "propostes_descartades": Lloc(PropostaDescartada.titular),
    "alliberaments": Lloc(AlliberamentPeriode.clau, (AlliberamentPeriode.tipus == "professor",)),
    "limits_examens": Lloc(ExamRestriccio.clau, (ExamRestriccio.tipus == "professors_limit_dies_especifics",)),
    "horari_estricte": Lloc(
        ExamRestriccio.configuracio, (ExamRestriccio.tipus == "professors_horari_estricte",), en_json=True
    ),
    "quota_candidats": Lloc(QuotaCandidat.professor),
}


class PurgaRepository:
    """Les files d'un interval [data_inici, data_final] (inclòs)."""

    @staticmethod
    def _per_interval(
        db: Session, data_inici: date, data_final: date
    ) -> dict[str, Query[Substitucio] | Query[Vigilancia] | Query[GrupAlliberat] | Query[AbsenciaCoberta]]:
        # Substitucions, vigilàncies i grups alliberats, per la columna `data`;
        # les absències cobertes que se solapen amb l'interval
        return {
            "substitucions": db.query(Substitucio).filter(
                Substitucio.data >= data_inici, Substitucio.data <= data_final
            ),
            "vigilancies": db.query(Vigilancia).filter(Vigilancia.data >= data_inici, Vigilancia.data <= data_final),
            "grups_alliberats": db.query(GrupAlliberat).filter(
                GrupAlliberat.data >= data_inici, GrupAlliberat.data <= data_final
            ),
            "baixes": db.query(AbsenciaCoberta).filter(
                AbsenciaCoberta.data_inici <= data_final, AbsenciaCoberta.data_final >= data_inici
            ),
        }

    @staticmethod
    def compta(db: Session, data_inici: date, data_final: date) -> dict[str, int]:
        return {nom: q.count() for nom, q in PurgaRepository._per_interval(db, data_inici, data_final).items()}

    @staticmethod
    def esborra(db: Session, data_inici: date, data_final: date, que: Iterable[str]) -> dict[str, int]:
        """Només el que diu `que`. Amb les substitucions, també els candidats de la
        quota de l'interval, que en depenen (no es compten a part, com a la pantalla)."""
        if "substitucions" in que:
            db.query(QuotaCandidat).filter(QuotaCandidat.data >= data_inici, QuotaCandidat.data <= data_final).delete(
                synchronize_session=False
            )
        return {
            nom: q.delete(synchronize_session=False) if nom in que else 0
            for nom, q in PurgaRepository._per_interval(db, data_inici, data_final).items()
        }

    @staticmethod
    def absencies_cobertes(db: Session, data_inici: date, data_final: date) -> list[AbsenciaCoberta]:
        """Les que toquen alguna data de l'interval, per data d'inici."""
        return (
            db.query(AbsenciaCoberta)
            .filter(AbsenciaCoberta.data_inici <= data_final, AbsenciaCoberta.data_final >= data_inici)
            .order_by(AbsenciaCoberta.data_inici)
            .all()
        )

    @staticmethod
    def versions_xml(db: Session, ids: Iterable[int]) -> list[XMLVersion]:
        return db.query(XMLVersion).filter(XMLVersion.id.in_(list(ids))).all()

    @staticmethod
    def paths_xml_excepte(db: Session, ids: Iterable[int]) -> set[str]:
        """Els fitxers de les versions que es queden."""
        return {v.path for v in db.query(XMLVersion).filter(~XMLVersion.id.in_(list(ids))).all()}

    @staticmethod
    def canvia_configuracio(db: Session, clau: str, valor: str) -> None:
        # Tot va en el commit de la purga
        db.query(Configuracio).filter(Configuracio.clau == clau).update(
            {Configuracio.valor: valor}, synchronize_session=False
        )

    @staticmethod
    def esborra_configuracio(db: Session, clau: str) -> None:
        db.query(Configuracio).filter(Configuracio.clau == clau).delete(synchronize_session=False)


class ProfessorsRepository:
    """Els professors de la BD (l'històric) i el seu nom a tots els registres."""

    @staticmethod
    def noms(db: Session) -> set[str]:
        return {nom for (nom,) in db.query(Professor.nom)}

    @staticmethod
    def get_by_nom(db: Session, nom: str) -> Professor | None:
        return db.query(Professor).filter(Professor.nom == nom).first()

    @staticmethod
    def registres(db: Session, noms: Iterable[str]) -> list[dict]:
        """De cada nom, quantes files hi ha a cada lloc on surt i entre quines dates."""
        docents: dict[str, dict] = {
            nom: {"nom": nom, "registres": {}, "inici": None, "final": None} for nom in sorted(noms, key=natural)
        }
        for clau, lloc in ON_SURT_EL_NOM.items():
            taula = lloc.columna.class_
            dates = taula in (Substitucio, Vigilancia)
            columnes = [lloc.nom, func.count()] + ([func.min(taula.data), func.max(taula.data)] if dates else [])
            for nom, n, *interval in db.query(*columnes).filter(*lloc.condicions).group_by(lloc.nom):
                if (docent := docents.get(nom)) is None:
                    continue
                docent["registres"][clau] = n
                if interval:
                    docent["inici"] = min(filter(None, (docent["inici"], interval[0])))
                    docent["final"] = max(filter(None, (docent["final"], interval[1])))
        for nom in ProfessorsRepository._a_l_ultim_horari(db, docents):
            docents[nom]["registres"]["ultim_horari"] = 1
        return list(docents.values())

    @staticmethod
    def _a_l_ultim_horari(db: Session, noms: Iterable[str]) -> set[str]:
        """Els que surten a l'últim horari del planificador: es busca el nom sencer
        a tot el text, perquè també és dins dels missatges."""
        horari = ConfiguracioRepository.get(db, CLAU_ULTIM_HORARI)
        if not horari:
            return set()
        return {
            nom
            for nom in noms
            if re.search(rf"(?<!\w){re.escape(json.dumps(nom, ensure_ascii=False)[1:-1])}(?!\w)", horari)
        }

    @staticmethod
    def reanomena_registres(db: Session, nom_actual: str, nom_nou: str) -> dict[str, int]:
        """Canvia el nom a totes les taules on surt; quantes files de cada. La
        preferència de l'Ordre de guàrdies s'esborra: el professor (inactiu) ja no
        és a l'horari i, si hi tornés, sortiria marcat, com un de nou."""
        counts = {
            clau: lloc.files(db, [nom_actual]).update(
                {lloc.columna: json.dumps(nom_nou, ensure_ascii=False) if lloc.en_json else nom_nou},
                synchronize_session=False,
            )
            for clau, lloc in ON_SURT_EL_NOM.items()
        }
        counts["ultim_horari"] = ProfessorsRepository._esborra_ultim_horari(db, [nom_actual])
        counts["ordre_guardies"] = ProfessorsRepository._esborra_preferencies(db, [nom_actual])
        counts["professor"] = (
            db.query(Professor)
            .filter(Professor.nom == nom_actual)
            .update({Professor.nom: nom_nou}, synchronize_session=False)
        )
        return counts

    @staticmethod
    def esborra_registres(db: Session, noms: Iterable[str]) -> int:
        """Treu els noms de totes les taules: les seves absències i preferències
        s'esborren; on feia de substitut, vigilant o titular, la fila es queda sense
        nom. Quantes files ha tocat."""
        noms = list(noms)
        # Els substituts de les absències que s'esborren: la seva encadenada ja no cal
        absencies = ON_SURT_EL_NOM["substitucions_absent"].files(db, noms).filter(Substitucio.substitut != "").all()
        encadenades = {(fila.data, fila.hora, fila.substitut) for fila in absencies}
        files = 0
        for lloc in ON_SURT_EL_NOM.values():
            consulta = lloc.files(db, noms)
            files += (
                consulta.delete(synchronize_session=False)
                if lloc.amb_la_fila
                else consulta.update(dict.fromkeys((lloc.columna, *lloc.amb_el_nom), ""), synchronize_session=False)
            )
        for data, hora, substitut in encadenades:
            de_l_hora = db.query(Substitucio).filter(Substitucio.data == data, Substitucio.hora == hora)
            if not de_l_hora.filter(
                Substitucio.substitut == substitut, Substitucio.tipus_absencia != "ENCADENADA"
            ).count():
                files += de_l_hora.filter(
                    Substitucio.professor_absent == substitut, Substitucio.tipus_absencia == "ENCADENADA"
                ).delete(synchronize_session=False)
        # Una hora sense cap fila coberta no té candidats de la quota
        coberta = exists().where(
            and_(
                Substitucio.data == QuotaCandidat.data,
                Substitucio.hora == QuotaCandidat.hora,
                Substitucio.substitut != "",
            )
        )
        db.query(QuotaCandidat).filter(~coberta).delete(synchronize_session=False)
        return files + ProfessorsRepository._esborra_ultim_horari(db, noms)

    @staticmethod
    def sense_registres(db: Session, noms: Iterable[str] | None = None) -> set[str]:
        """Els que no surten a cap registre (per defecte, dels de la llista de professors)."""
        sense = ProfessorsRepository.noms(db) if noms is None else set(noms)
        for lloc in ON_SURT_EL_NOM.values():
            if not sense:
                return sense
            sense -= {nom for (nom,) in db.query(lloc.nom).filter(*lloc.condicions).distinct()}
        return sense - ProfessorsRepository._a_l_ultim_horari(db, sense)

    @staticmethod
    def esborra(db: Session, noms: Iterable[str]) -> int:
        """De la llista de professors i de les preferències que només en porten el nom."""
        noms = list(noms)
        ProfessorsRepository._esborra_preferencies(db, noms)
        return db.query(Professor).filter(Professor.nom.in_(noms)).delete(synchronize_session=False)

    @staticmethod
    def _esborra_ultim_horari(db: Session, noms: Iterable[str]) -> int:
        if not ProfessorsRepository._a_l_ultim_horari(db, noms):
            return 0
        PurgaRepository.esborra_configuracio(db, CLAU_ULTIM_HORARI)
        return 1

    @staticmethod
    def _esborra_preferencies(db: Session, noms: Iterable[str]) -> int:
        return (
            db.query(OrdreGuardiesProfessor)
            .filter(OrdreGuardiesProfessor.professor.in_(noms))
            .delete(synchronize_session=False)
        )
