"""Les consultes dels recomptes."""

from datetime import date, datetime

from sqlalchemy import String, func
from sqlalchemy.orm import Session

from models import Substitucio, Vigilancia
from substitucions.files import FilaSubstitucio
from vigilancies.files import FilaVigilancia


def _fila_substitucio(sub: Substitucio) -> FilaSubstitucio:
    """Una substitució sencera, amb els valors de la taula: les dates i el
    moment de modificació en el format SQL històric, i un text
    buit com a "" (com SubstitucioRepository.get_by_date)."""
    fila = {}
    for columna in Substitucio.__table__.columns:
        if columna.name == "created_at":  # cap recompte no el llegeix
            continue
        valor = getattr(sub, columna.key)
        if isinstance(valor, datetime):
            valor = valor.strftime("%Y-%m-%d %H:%M:%S.%f")
        elif valor is None and isinstance(columna.type, String):
            valor = ""
        fila[columna.name] = valor
    return FilaSubstitucio(**fila)


class RecomptesRepository:
    @staticmethod
    def substitucions_entre(db: Session, data_inici: date, data_final: date) -> list[FilaSubstitucio]:
        """Totes les substitucions de l'interval (els dos dies inclosos), per
        data i, dins de cada dia, en l'ordre en què es van crear (l'ordre
        decideix els empats dels rànquings de l'informe)."""
        files = (
            db.query(Substitucio)
            .filter(Substitucio.data >= data_inici, Substitucio.data <= data_final)
            .order_by(Substitucio.data, Substitucio.id)
            .all()
        )
        return [_fila_substitucio(sub) for sub in files]

    @staticmethod
    def dels_tipus_entre(
        db: Session, data_inici: date, data_final: date, tipus: tuple[str, ...]
    ) -> list[FilaSubstitucio]:
        """Les files d'aquests `tipus` de l'interval, només amb la data, l'hora,
        l'absent, el substitut, el tipus, el grup i l'aula (els textos buits
        com a ""), en el mateix ordre que substitucions_entre."""
        files = (
            db.query(
                Substitucio.data,
                Substitucio.hora,
                Substitucio.professor_absent,
                Substitucio.substitut,
                Substitucio.tipus_absencia,
                Substitucio.grup,
                Substitucio.aula,
            )
            .filter(Substitucio.data >= data_inici, Substitucio.data <= data_final)
            .filter(Substitucio.tipus_absencia.in_(tipus))
            .order_by(Substitucio.data, Substitucio.id)
            .all()
        )
        return [
            FilaSubstitucio(
                data=d,
                hora=h or "",
                professor_absent=p or "",
                substitut=s or "",
                tipus_absencia=t or "",
                grup=g or "",
                aula=a or "",
            )
            for d, h, p, s, t, g, a in files
        ]

    @staticmethod
    def _amb_substitut(db: Session, data_inici: date | None, data_final: date | None, *columnes):
        """Les files amb substitut de l'interval (sense una de les dates, no hi
        té límit), en el mateix ordre que substitucions_entre."""
        query = db.query(*columnes).filter(func.trim(func.coalesce(Substitucio.substitut, "")) != "")
        if data_inici:
            query = query.filter(Substitucio.data >= data_inici)
        if data_final:
            query = query.filter(Substitucio.data <= data_final)
        return query.order_by(Substitucio.data, Substitucio.id)

    @staticmethod
    def amb_substitut_entre(db: Session, data_inici: date | None, data_final: date | None) -> list[FilaSubstitucio]:
        """Les files amb substitut de l'interval, senceres."""
        return [
            _fila_substitucio(sub)
            for sub in RecomptesRepository._amb_substitut(db, data_inici, data_final, Substitucio)
        ]

    @staticmethod
    def franges_amb_substitut_entre(
        db: Session, data_inici: date | None, data_final: date | None
    ) -> list[FilaSubstitucio]:
        """Les mateixes files, només amb el substitut, la data i
        l'hora: el que cal per comptar-les per franja, sense llegir-les
        senceres."""
        files = RecomptesRepository._amb_substitut(
            db, data_inici, data_final, Substitucio.substitut, Substitucio.data, Substitucio.hora
        )
        return [FilaSubstitucio(substitut=s, data=d, hora=h) for s, d, h in files]

    @staticmethod
    def vigilancies_entre(db: Session, data_inici: date, data_final: date) -> list[FilaVigilancia]:
        """Les vigilàncies d'examen de l'interval: data, hora, vigilant,
        grups i aula, per data, hora i ordre."""
        files = (
            db.query(Vigilancia.data, Vigilancia.hora, Vigilancia.vigilant, Vigilancia.grups, Vigilancia.aula)
            .filter(Vigilancia.data >= data_inici, Vigilancia.data <= data_final)
            .order_by(Vigilancia.data, Vigilancia.hora, Vigilancia.ordre, Vigilancia.id)
            .all()
        )
        return [
            FilaVigilancia(data=data, hora=hora, vigilant=vigilant or "", grups=grups or "", aula=aula or "")
            for data, hora, vigilant, grups, aula in files
        ]
