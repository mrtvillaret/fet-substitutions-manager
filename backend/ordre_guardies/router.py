"""Rutes de l'«Ordre de guàrdies» (pantalla de Substitucions). Tothom el pot
consultar i exportar (només llegeix); els valors per defecte, només un admin."""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from auth.dependencies import get_current_user, require_admin
from auth.domain import UsuariActual
from dependencies import dia_del_calendari, get_db, get_db_lectura
from horari.domain import Dia
from ordre_guardies import services
from ordre_guardies.schemas import DialegResponse, Format, Orientacio, SuccessResponse, TriaRequest

router = APIRouter(prefix="/api/ordre-guardies", tags=["Ordre de guàrdies"])


@router.get("", response_model=DialegResponse)
def ordre_guardies_dialeg(db: Session = Depends(get_db), dia: Dia = Depends(dia_del_calendari)):
    return services.dialeg(db, dia)


@router.put("", response_model=SuccessResponse, dependencies=[Depends(require_admin)])
def ordre_guardies_desa(tria: TriaRequest, db: Session = Depends(get_db), dia: Dia = Depends(dia_del_calendari)):
    services.desa_per_defecte(db, dia, tria.activitats, tria.professors)
    return {"success": True}


@router.post("/exporta")
def ordre_guardies_exporta(
    tria: TriaRequest,
    format: Format = "odt",
    orientacio: Orientacio = "horitzontal",  # només l'ODT i el DOCX; no es desa
    fetes: bool = False,  # les substitucions fetes al costat de cada nom; no es desa
    tocava: bool = False,  # només superadmin: fetes i part de la quota a la franja; no es desa
    anteriors: bool = False,  # només superadmin: els candidats del curs que ja no hi surten; no es desa
    db: Session = Depends(get_db_lectura),  # només llegeix
    dia: Dia = Depends(dia_del_calendari),
    usuari: UsuariActual = Depends(get_current_user),
):
    if (tocava or anteriors) and not usuari.es_super_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permisos insuficients")
    contingut, tipus, nom = services.exporta(
        db, dia, tria.activitats, tria.professors, orientacio, format, fetes, tocava, anteriors
    )
    return Response(contingut, media_type=tipus, headers={"Content-Disposition": f'attachment; filename="{nom}"'})
