"""
Rutes de /api/prioritats:
- Categories i assignatures de prioritat (llistar; es desen totes d'una
  vegada amb «Desar tot»)
- Llista de no substituir
(Les activitats alliberables són al mòdul grups/; les absències cobertes, abans
«professors de baixa», a absencia_coberta/.)
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from dependencies import dia_del_calendari, get_db
from horari.domain import Dia
from noms import NomNet
from parametres import Data
from prioritats import services
from prioritats.schemas import (
    AssignaturesPrioritatResponse,
    CategoriesResponse,
    CreacioResponse,
    NoSubstituirRequest,
    NoSubstituirResponse,
    PrioritatsRequest,
    SuccessResponse,
)

router = APIRouter(prefix="/api/prioritats", tags=["Prioritats i Professors"])


# ===== CATEGORIES I ASSIGNATURES DE PRIORITAT =====


@router.get("/categories", response_model=CategoriesResponse)
def get_categories(db: Session = Depends(get_db)):
    """Retorna totes les categories de prioritat"""
    return {"categories": services.llista_categories(db)}


@router.get("/assignatures", response_model=AssignaturesPrioritatResponse)
def get_assignatures_prioritat(db: Session = Depends(get_db), dia: Dia = Depends(dia_del_calendari)):
    """Totes les assignatures amb prioritat i si són a l'horari de la data (sense data, avui)"""
    return {"assignatures": services.llista_assignatures(db, dia)}


# ===== NO SUBSTITUIR =====


@router.get("/no-substituir", response_model=NoSubstituirResponse)
def get_no_substituir(db: Session = Depends(get_db)):
    """Retorna les assignatures que no es substitueixen avui i les entrades
    amb data d'inici o de fi futura"""
    return services.llista_no_substituir(db)


@router.post("/no-substituir", response_model=CreacioResponse)
def create_no_substituir(data: NoSubstituirRequest, db: Session = Depends(get_db)):
    """Afegeix una assignatura a no substituir"""
    assignatura = data.assignatura
    no_subst_id = services.afegeix_no_substituir(db, assignatura, data.data)
    return {"success": True, "id": no_subst_id}


@router.delete("/no-substituir/{assignatura:path}", response_model=SuccessResponse)
def delete_no_substituir(assignatura: NomNet, db: Session = Depends(get_db), data: Data | None = None):
    """Treu una assignatura de no substituir a partir de `data` (per defecte avui).
    També la buida («»): el centre que ho vol pot cobrir les hores sense activitat."""
    services.treu_no_substituir(db, assignatura, data)
    return {"success": True}


# ===== DESAR TOTES LES PRIORITATS =====


@router.put("/desar-tot", response_model=SuccessResponse)
def desar_totes_prioritats(data: PrioritatsRequest, db: Session = Depends(get_db)):
    """
    Desa totes les prioritats d'una vegada:
    - Recrea categories amb el nou ordre
    - Actualitza assignatures i pesos
    """
    services.desa_totes(db, data.ordre_categories, data.pesos, data.categories_actives)
    return {
        "success": True,
    }
