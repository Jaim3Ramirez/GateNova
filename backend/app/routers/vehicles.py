from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..core.dependencies import paginated_response, pagination_params, save_or_409

router = APIRouter(prefix="/api", tags=["Vehículos"])


@router.get("/vehicles", response_model=schemas.PaginatedResponse)
def list_vehicles(
    pagination=Depends(pagination_params),
    db: Session = Depends(get_db),
):
    page, page_size = pagination
    total = db.scalar(select(func.count()).select_from(models.Vehicle)) or 0
    items = db.scalars(
        select(models.Vehicle)
        .order_by(models.Vehicle.vehicle_id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return paginated_response(items, total, page, page_size, schemas.VehicleOut)


@router.post("/vehicles", response_model=schemas.VehicleOut, status_code=201)
def create_vehicle(data: schemas.VehicleCreate, db: Session = Depends(get_db)):
    if data.status not in {"active", "inactive"}:
        raise HTTPException(422, "El estado debe ser active o inactive.")
    if not db.get(models.User, data.user_id):
        raise HTTPException(404, "El usuario relacionado no existe.")
    item = models.Vehicle(**data.model_dump())
    db.add(item)
    save_or_409(db)
    db.refresh(item)
    return item


@router.delete("/vehicles/{vehicle_id}", status_code=204)
def delete_vehicle(vehicle_id: int, db: Session = Depends(get_db)):
    item = db.get(models.Vehicle, vehicle_id)
    if not item:
        raise HTTPException(404, "Vehículo no encontrado.")
    try:
        db.delete(item)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409,
            "No se puede eliminar: el vehículo aparece en el historial de accesos.",
        )
    return None
