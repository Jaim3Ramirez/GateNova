from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db

router = APIRouter(prefix="/api", tags=["RFID"])


@router.post("/rfid")
def read_rfid(data: schemas.RFIDRequest, db: Session = Depends(get_db)):
    uid = data.uid.strip().upper().replace(" ", "")

    if data.access_type not in {"entry", "exit"}:
        raise HTTPException(422, "Tipo de acceso no válido.")

    point = db.scalar(
        select(models.AccessPoint).where(
            models.AccessPoint.direction == data.access_type,
            models.AccessPoint.status == "active",
        )
    )
    if not point:
        raise HTTPException(
            409,
            "No existe un punto de acceso activo para esta dirección.",
        )

    card = db.scalar(
        select(models.Card).where(
            func.upper(func.replace(models.Card.card_code, " ", "")) == uid
        )
    )

    vehicle = None
    reason = None
    result = "denied"

    if not card:
        reason = "Tarjeta no registrada."
    elif card.status != "active":
        reason = "La tarjeta no está activa."
    else:
        vehicles = db.scalars(
            select(models.Vehicle).where(
                models.Vehicle.user_id == card.user_id,
                models.Vehicle.status == "active",
            )
        ).all()

        if len(vehicles) == 1:
            vehicle = vehicles[0]
            result = "authorized"
            reason = "Acceso autorizado."
        elif len(vehicles) == 0:
            reason = "El usuario no tiene un vehículo activo."
        else:
            reason = "El usuario tiene más de un vehículo activo."

    log = models.AccessLog(
        access_type=data.access_type,
        access_result=result,
        card_id=card.card_id if card else None,
        vehicle_id=vehicle.vehicle_id if vehicle else None,
        access_point_id=point.access_point_id,
        card_code_read=data.uid,
        reason=reason,
    )
    db.add(log)

    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(500, "No se pudo registrar el acceso.")

    return {
        "access_result": result,
        "message": reason,
        "uid": data.uid,
        "access_type": data.access_type,
        "vehicle_id": vehicle.vehicle_id if vehicle else None,
    }
