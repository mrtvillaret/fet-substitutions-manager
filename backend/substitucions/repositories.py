"""Repositori de substitucions."""

from collections.abc import Iterable
from datetime import date, datetime, timedelta

from sqlalchemy import and_, func
from sqlalchemy.orm import Query, Session
from sqlalchemy.orm.attributes import InstrumentedAttribute

from cursos.repositories import CursRepository
from models import QuotaCandidat, Substitucio
from substitucions.files import FilaSubstitucio

# Sense cap curs definit, fins on mira enrere la quota (candidats i fetes). Amb
# curs, només es compta el curs del dia (a cada curs nou la quota torna a començar).
HISTORIAL_QUOTA = timedelta(days=2 * 365)


def interval_del_curs(db: Session, data: date) -> tuple[date, date | None]:
    """L'interval del curs de `data` (fi None: obert); sense curs definit, els
    dos últims anys (HISTORIAL_QUOTA)."""
    curs = CursRepository.get_for_date(db, data)
    if not curs:
        return data - HISTORIAL_QUOTA, None
    return curs.data_inici, curs.data_fi


def _del_curs(consulta: Query, columna: InstrumentedAttribute, db: Session, data: date) -> Query:
    """Només les files del curs de `data` (`interval_del_curs`)."""
    inici, fi = interval_del_curs(db, data)
    consulta = consulta.filter(columna >= inici)
    return consulta.filter(columna <= fi) if fi else consulta


class SubstitucioRepository:
    """Operacions CRUD per substitucions"""

    @staticmethod
    def get_by_date(db: Session, data: date) -> list[FilaSubstitucio]:
        """Totes les files del dia, en el mateix ordre i amb els mateixos buits."""
        subs = db.query(Substitucio).filter(Substitucio.data == data).all()
        return [
            FilaSubstitucio(
                id=str(sub.id),
                data=sub.data,
                hora=sub.hora,
                professor_absent=sub.professor_absent,
                assignatura=sub.assignatura or "",
                grup=sub.grup or "",
                aula=sub.aula or "",
                substitut=sub.substitut or "",
                tipus_substitut=sub.tipus_substitut or "",
                tipus_absencia=sub.tipus_absencia or "",
                comentaris=sub.comentaris or "",
                updated_at=sub.updated_at.isoformat() if sub.updated_at else None,
            )
            for sub in subs
        ]

    @staticmethod
    def fetes_del_curs(db: Session, data: date) -> list[tuple[date, str, str]]:
        """(data, hora, substitut) de les files amb substitut del curs de `data`
        (_del_curs), també el mateix dia i els futurs."""
        consulta = _del_curs(
            db.query(Substitucio.data, Substitucio.hora, Substitucio.substitut), Substitucio.data, db, data
        )
        files = consulta.filter(Substitucio.substitut.isnot(None), Substitucio.substitut != "")
        return [(d, hora, substitut) for d, hora, substitut in files.order_by(Substitucio.data, Substitucio.id)]

    @staticmethod
    def primer_dia_amb_feina(db: Session, noms: set[str], des_de: date) -> dict[str, date]:
        """De cada nom, el primer dia que hi és com a absent o com a substitut."""
        primers: dict[str, date] = {}
        for columna in (Substitucio.professor_absent, Substitucio.substitut):
            files = db.query(columna, func.min(Substitucio.data)).filter(columna.in_(noms), Substitucio.data >= des_de)
            for nom, dia in files.group_by(columna):
                primers[nom] = min(dia, primers.get(nom, dia))
        return primers

    @staticmethod
    def dates_entre(db: Session, inici: date, final: date) -> set[date]:
        """Les dates (date) entre `inici` i `final`, incloses, que tenen alguna fila."""
        files = db.query(Substitucio.data).filter(Substitucio.data >= inici, Substitucio.data <= final)
        return {d for (d,) in files.distinct()}

    @staticmethod
    def grups_usats(db: Session) -> set:
        """Els grups (tal com estan desats) de totes les files de l'historial."""
        files = db.query(Substitucio.grup).filter(Substitucio.grup.isnot(None), Substitucio.grup != "")
        return {g for (g,) in files.distinct()}

    @staticmethod
    def get_by_date_hour_and_type(db: Session, data: date, hora: str, tipus_absencia: str) -> list[Substitucio]:
        """Retorna les files d'una data i hora amb el tipus indicat."""
        return (
            db.query(Substitucio)
            .filter(
                and_(
                    Substitucio.data == data,
                    Substitucio.hora == hora,
                    Substitucio.tipus_absencia == tipus_absencia,
                )
            )
            .all()
        )

    @staticmethod
    def get_absences_by_date_and_hour(db: Session, data: date, hora: str) -> list[Substitucio]:
        """Retorna absències i serveis, sense les files derivades."""
        return (
            db.query(Substitucio)
            .filter(
                and_(
                    Substitucio.data == data,
                    Substitucio.hora == hora,
                    Substitucio.tipus_absencia.notin_(["VIGILANCIA", "ENCADENADA", "VIGILANCIA_ABSENT"]),
                )
            )
            .all()
        )

    @staticmethod
    def delete_by_ids(db: Session, sub_ids: list[int]) -> int:
        """Esborra en bloc sense fer commit; la transacció la conserva el servei."""
        return db.query(Substitucio).filter(Substitucio.id.in_(sub_ids)).delete(synchronize_session="fetch")

    @staticmethod
    def create(db: Session, sub_data: dict) -> Substitucio:
        """Crea una nova substitució"""
        sub = Substitucio(
            data=sub_data["data"],
            hora=sub_data["hora"],
            professor_absent=sub_data["professor_absent"],
            assignatura=sub_data.get("assignatura", ""),
            grup=sub_data.get("grup", ""),
            aula=sub_data.get("aula", ""),
            substitut=sub_data.get("substitut", ""),
            tipus_substitut=sub_data.get("tipus_substitut", ""),
            tipus_absencia=sub_data.get("tipus_absencia", ""),
            comentaris=sub_data.get("comentaris", ""),
        )
        db.add(sub)
        db.flush()
        db.refresh(sub)
        return sub

    @staticmethod
    def update(db: Session, sub_id: int, updates: dict, *, updated_at_esperat: str | None = None) -> Substitucio | None:
        """Actualitza una substitució"""
        sub = db.query(Substitucio).filter(Substitucio.id == sub_id).first()
        if not sub:
            return None

        if updated_at_esperat is not None:
            # El predicat i l'escriptura són una única operació de la BD.
            valors = {k: v for k, v in updates.items() if hasattr(sub, k) and getattr(sub, k) != v}
            # Un canvi buit també comprova la versió i conserva el timestamp.
            valors = valors or {"updated_at": sub.updated_at}
            afectades = (
                db.query(Substitucio)
                .filter(Substitucio.id == sub_id, Substitucio.updated_at == datetime.fromisoformat(updated_at_esperat))
                .update(valors, synchronize_session=False)
            )
            if afectades != 1:
                return None
            db.refresh(sub)
            return sub

        for key, value in updates.items():
            if hasattr(sub, key):
                setattr(sub, key, value)

        db.flush()
        db.refresh(sub)
        return sub

    @staticmethod
    def delete(db: Session, sub_id: int) -> bool:
        """Elimina una substitució"""
        sub = db.query(Substitucio).filter(Substitucio.id == sub_id).first()
        if not sub:
            return False

        db.delete(sub)
        db.flush()
        return True

    @staticmethod
    def esborra_vigilancies_del_dia(db: Session, data: date) -> None:
        """Les files de vigilant absent (tipus VIGILANCIA) d'un dia."""
        db.query(Substitucio).filter(Substitucio.data == data, Substitucio.tipus_absencia == "VIGILANCIA").delete(
            synchronize_session=False
        )


class QuotaCandidatRepository:
    """Qui podia cobrir cada data i hora quan el motor hi va triar (quota_candidats)."""

    @staticmethod
    def desa_hora(db: Session, data: date, hora: str, candidats: Iterable[tuple[str, str, int]]) -> None:
        """Substitueix els candidats de la data i hora per aquests (professor, activitat, pes)."""
        db.query(QuotaCandidat).filter(QuotaCandidat.data == data, QuotaCandidat.hora == hora).delete(
            synchronize_session=False
        )
        db.add_all(
            QuotaCandidat(data=data, hora=hora, professor=professor, activitat=activitat, pes=pes)
            for professor, activitat, pes in candidats
        )
        db.flush()

    @staticmethod
    def hores_del_dia(db: Session, data: date) -> set[str]:
        """Les hores de `data` que tenen candidats desats."""
        return {hora for (hora,) in db.query(QuotaCandidat.hora).filter(QuotaCandidat.data == data).distinct()}

    @staticmethod
    def del_curs(db: Session, data: date) -> list[tuple[date, str, str, str, int]]:
        """(data, hora, professor, activitat, pes) del curs de `data` (_del_curs),
        també el mateix dia i els futurs, per data i hora."""
        consulta = _del_curs(
            db.query(
                QuotaCandidat.data,
                QuotaCandidat.hora,
                QuotaCandidat.professor,
                QuotaCandidat.activitat,
                QuotaCandidat.pes,
            ),
            QuotaCandidat.data,
            db,
            data,
        )
        files = consulta.order_by(QuotaCandidat.data, QuotaCandidat.hora, QuotaCandidat.professor)
        return [(d, hora, professor, activitat, pes) for d, hora, professor, activitat, pes in files]
