"""
Rutes de governança de dades (RGPD), només admin: només HTTP; la lògica, a
services.py.

- POST /api/dades/purga/analitzar  → manifest (només lectura) del que s'esborraria.
- POST /api/dades/purga/executar   → esborra realment (requereix confirmar=True).
- GET /api/dades/professors → tots els de la BD, amb els seus registres i si es poden tocar.
- POST /api/dades/professors/reanomena i /esborra → anonimitzar-ne un o treure'n del tot.
- GET /api/dades/restes i POST /api/dades/restes/esborra → noms i fitxers que ja no són enlloc.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from auth.dependencies import get_current_user
from dades import services
from dades.schemas import (
    AnalisiPurgaRequest,
    AnalisiPurgaResponse,
    DocentsEsborratsResponse,
    EsborraDocentsRequest,
    EsborraRestesRequest,
    ExecutarPurgaRequest,
    ProfessorsDeLaBdResponse,
    PurgaResponse,
    ReanomenaRequest,
    ReanomenaResponse,
    RestesEsborradesResponse,
    RestesResponse,
)
from dependencies import get_db, get_db_lectura

router = APIRouter(prefix="/api/dades", tags=["Governança de dades"])


@router.post("/purga/analitzar", response_model=AnalisiPurgaResponse, response_model_exclude_unset=True)
def analitzar_purga(
    req: AnalisiPurgaRequest, db: Session = Depends(get_db_lectura), current_user=Depends(get_current_user)
):
    """Retorna el manifest (només lectura) de tot el que eliminaria la purga."""
    return services.analitzar_purga(db, req.data_inici, req.data_final)


@router.post("/purga/executar", response_model=PurgaResponse, response_model_exclude_unset=True)
def executar_purga(req: ExecutarPurgaRequest, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """Esborra realment les dades de l'interval. Requereix confirmar=True."""
    return services.executar_purga(db, current_user.institucio, req)


@router.get("/professors", response_model=ProfessorsDeLaBdResponse)
def llista_professors(db: Session = Depends(get_db_lectura), current_user=Depends(get_current_user)):
    """Els professors de la BD: què hi ha de cadascun i si es pot reanomenar o esborrar."""
    return {"professors": services.llista_professors_db(db, current_user.institucio)}


@router.post("/professors/reanomena", response_model=ReanomenaResponse, response_model_exclude_unset=True)
def reanomena_professor(req: ReanomenaRequest, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """Reanomena/anonimitza un professor inactiu a tots els registres."""
    counts = services.reanomena_professor(db, current_user.institucio, req.nom_actual, req.nom_nou)
    return {"ok": True, "counts": counts, "total": sum(counts.values())}


@router.post("/professors/esborra", response_model=DocentsEsborratsResponse)
def esborra_professors(
    req: EsborraDocentsRequest, db: Session = Depends(get_db), current_user=Depends(get_current_user)
):
    """Treu del tot professors que ja no són a l'horari. És irreversible."""
    return services.esborra_professors(db, current_user.institucio, req.noms)


@router.get("/restes", response_model=RestesResponse)
def llista_restes(db: Session = Depends(get_db_lectura), current_user=Depends(get_current_user)):
    """Els noms sense cap dada i els fitxers d'horari que no són de cap versió."""
    return services.restes(db, current_user.institucio)


@router.post("/restes/esborra", response_model=RestesEsborradesResponse)
def esborra_restes(req: EsborraRestesRequest, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    """Esborra les restes triades (les que encara ho són). És irreversible."""
    return services.esborra_restes(db, current_user.institucio, req.docents, req.fitxers)
