import csv
from datetime import date, datetime, time, timedelta, timezone
from io import StringIO

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from .. import models, schemas
from ..database import get_db
from ..core.dependencies import paginated_response, pagination_params, save_or_409

router = APIRouter(prefix="/api", tags=["Registros de acceso"])


@router.get("/access-logs", response_model=schemas.PaginatedResponse)
def list_access_logs(
    pagination=Depends(pagination_params),
    db: Session = Depends(get_db),
):
    page, page_size = pagination
    total = db.scalar(select(func.count()).select_from(models.AccessLog)) or 0
    items = db.scalars(
        select(models.AccessLog)
        .order_by(models.AccessLog.access_datetime.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return paginated_response(items, total, page, page_size, schemas.AccessLogOut)


@router.get("/access-logs/report")
def export_access_logs_report(
    start_date: date = Query(...),
    end_date: date | None = Query(None),
    db: Session = Depends(get_db),
):
    last_date = end_date or start_date
    if last_date < start_date:
        raise HTTPException(
            422,
            "La fecha final no puede ser anterior a la fecha inicial.",
        )

    start = datetime.combine(start_date, time.min).replace(tzinfo=timezone.utc)
    end_exclusive = datetime.combine(
        last_date + timedelta(days=1),
        time.min,
    ).replace(tzinfo=timezone.utc)
    logs = db.scalars(
        select(models.AccessLog)
        .options(
            joinedload(models.AccessLog.card),
            joinedload(models.AccessLog.vehicle),
            joinedload(models.AccessLog.access_point),
        )
        .where(
            models.AccessLog.access_datetime >= start,
            models.AccessLog.access_datetime < end_exclusive,
        )
        .order_by(models.AccessLog.access_datetime.asc())
    ).all()

    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "ID del registro",
            "Fecha y hora",
            "Movimiento",
            "Resultado",
            "Tarjeta",
            "Vehículo",
            "Punto de acceso",
            "Motivo",
        ]
    )
    for log in logs:
        writer.writerow(
            [
                log.access_log_id,
                log.access_datetime.isoformat(),
                "Entrada" if log.access_type == "entry" else "Salida",
                "Autorizado" if log.access_result == "authorized" else "Rechazado",
                log.card_code_read or (log.card.card_code if log.card else ""),
                log.vehicle.plate if log.vehicle else "",
                log.access_point.name,
                log.reason or "",
            ]
        )

    filename = (
        f"reporte-registros-{start_date.isoformat()}-{last_date.isoformat()}.csv"
    )
    return Response(
        content="\ufeff" + output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/access-logs",
    response_model=schemas.AccessLogOut,
    status_code=201,
)
def create_access_log(
    data: schemas.AccessLogCreate,
    db: Session = Depends(get_db),
):
    if data.access_type not in {"entry", "exit"}:
        raise HTTPException(422, "El tipo debe ser entry o exit.")
    if data.access_result not in {"authorized", "denied"}:
        raise HTTPException(422, "El resultado debe ser authorized o denied.")
    point = db.get(models.AccessPoint, data.access_point_id)
    if not point:
        raise HTTPException(404, "El punto de acceso no existe.")
    if data.card_id is not None and not db.get(models.Card, data.card_id):
        raise HTTPException(404, "La tarjeta no existe.")
    if data.vehicle_id is not None and not db.get(models.Vehicle, data.vehicle_id):
        raise HTTPException(404, "El vehículo no existe.")
    item = models.AccessLog(**data.model_dump())
    db.add(item)
    save_or_409(db)
    db.refresh(item)
    return item
