from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..core.dependencies import paginated_response, pagination_params, save_or_409

router = APIRouter(prefix="/api", tags=["Tarjetas"])


@router.get("/cards", response_model=schemas.PaginatedResponse)
def list_cards(
    pagination=Depends(pagination_params),
    db: Session = Depends(get_db),
):
    page, page_size = pagination
    total = db.scalar(select(func.count()).select_from(models.Card)) or 0
    items = db.scalars(
        select(models.Card)
        .order_by(models.Card.card_id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return paginated_response(items, total, page, page_size, schemas.CardOut)


@router.post("/cards", response_model=schemas.CardOut, status_code=201)
def create_card(data: schemas.CardCreate, db: Session = Depends(get_db)):
    if data.status not in {"active", "disabled", "lost"}:
        raise HTTPException(422, "Estado no válido.")
    if not db.get(models.User, data.user_id):
        raise HTTPException(404, "El usuario relacionado no existe.")
    item = models.Card(**data.model_dump())
    db.add(item)
    save_or_409(db)
    db.refresh(item)
    return item


@router.delete("/cards/{card_id}", status_code=204)
def delete_card(card_id: int, db: Session = Depends(get_db)):
    item = db.get(models.Card, card_id)
    if not item:
        raise HTTPException(404, "Tarjeta no encontrada.")
    try:
        db.delete(item)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409,
            "No se puede eliminar: la tarjeta aparece en el historial de accesos. ",
        )
    return None
