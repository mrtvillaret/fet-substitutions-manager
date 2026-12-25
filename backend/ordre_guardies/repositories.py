"""Els valors per defecte de l'«Ordre de guàrdies» del centre (els desa un admin)."""

from sqlalchemy.orm import Session

from models import OrdreGuardiesActivitat, OrdreGuardiesProfessor


class OrdreGuardiesRepository:
    @staticmethod
    def activitats(db: Session) -> dict[str, tuple[str, bool, int | None]]:
        """{activitat: (abreviatura, surt, posició)}"""
        return {f.activitat: (f.abreviatura, f.surt, f.posicio) for f in db.query(OrdreGuardiesActivitat).all()}

    @staticmethod
    def professors(db: Session) -> dict[str, bool]:
        """{professor: surt}"""
        return {f.professor: f.surt for f in db.query(OrdreGuardiesProfessor).all()}

    @staticmethod
    def desa(db: Session, activitats: list[tuple[str, str, bool, int]], professors: list[tuple[str, bool]]) -> None:
        """Desa (o canvia) aquestes files; les altres (p. ex. d'una activitat que ja no
        és a Prioritats) no es toquen. Sense commit."""
        for nom, abreviatura, surt, posicio in activitats:
            db.merge(OrdreGuardiesActivitat(activitat=nom, abreviatura=abreviatura, surt=surt, posicio=posicio))
        for nom, surt in professors:
            db.merge(OrdreGuardiesProfessor(professor=nom, surt=surt))
        db.flush()
