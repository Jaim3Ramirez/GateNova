from datetime import date, datetime, time, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..services.users import read_user_roles

router = APIRouter(prefix="/api", tags=["Panel"])


@router.get("/health")
def health():
    return {"status": "ok", "app": "GateNova"}


@router.get("/dashboard", response_model=schemas.DashboardOut)
def dashboard(db: Session = Depends(get_db)):
    today = date.today()
    start = datetime.combine(today, time.min).replace(tzinfo=timezone.utc)
    end = datetime.combine(today, time.max).replace(tzinfo=timezone.utc)
    access_today = (
        db.scalar(
            select(func.count())
            .select_from(models.AccessLog)
            .where(
                models.AccessLog.access_datetime >= start,
                models.AccessLog.access_datetime <= end,
            )
        )
        or 0
    )
    denied_today = (
        db.scalar(
            select(func.count())
            .select_from(models.AccessLog)
            .where(
                models.AccessLog.access_datetime >= start,
                models.AccessLog.access_datetime <= end,
                models.AccessLog.access_result == "denied",
            )
        )
        or 0
    )
    active_points = (
        db.scalar(
            select(func.count())
            .select_from(models.AccessPoint)
            .where(models.AccessPoint.status == "active")
        )
        or 0
    )
    total_points = (
        db.scalar(select(func.count()).select_from(models.AccessPoint)) or 0
    )

    logs = db.scalars(
        select(models.AccessLog)
        .where(models.AccessLog.access_result == "authorized")
        .order_by(models.AccessLog.access_datetime.asc())
    ).all()
    inside = set()
    for log in logs:
        if log.vehicle_id is None:
            continue
        if log.access_type == "entry":
            inside.add(log.vehicle_id)
        elif log.access_type == "exit":
            inside.discard(log.vehicle_id)

    return {
        "access_today": access_today,
        "vehicles_inside_estimate": len(inside),
        "denied_today": denied_today,
        "active_points": active_points,
        "total_points": total_points,
    }


@router.get("/user-roles")
def list_user_roles(db: Session = Depends(get_db)):
    return read_user_roles(db)
