from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..core.dependencies import paginated_response, pagination_params, save_or_409

router = APIRouter(prefix="/api", tags=["Puntos de acceso"])


@router.get("/access-points", response_model=schemas.PaginatedResponse)
def list_access_points(
    pagination=Depends(pagination_params),
    db: Session = Depends(get_db),
):
    page, page_size = pagination
    total = db.scalar(select(func.count()).select_from(models.AccessPoint)) or 0
    items = db.scalars(
        select(models.AccessPoint)
        .order_by(models.AccessPoint.access_point_id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return paginated_response(items, total, page, page_size, schemas.AccessPointOut)


@router.post(
    "/access-points",
    response_model=schemas.AccessPointOut,
    status_code=201,
)
def create_access_point(
    data: schemas.AccessPointCreate,
    db: Session = Depends(get_db),
):
    if data.direction not in {"entry", "exit"}:
        raise HTTPException(422, "La dirección debe ser entry o exit.")
    if data.status not in {"active", "inactive"}:
        raise HTTPException(422, "El estado debe ser active o inactive.")
    item = models.AccessPoint(**data.model_dump())
    db.add(item)
    save_or_409(db)
    db.refresh(item)
    return item


@router.delete("/access-points/{access_point_id}", status_code=204)
def delete_access_point(access_point_id: int, db: Session = Depends(get_db)):
    item = db.get(models.AccessPoint, access_point_id)
    if not item:
        raise HTTPException(404, "Punto de acceso no encontrado.")
    try:
        db.delete(item)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409,
            "No se puede eliminar: el punto aparece en el historial.",
        )
    return None
