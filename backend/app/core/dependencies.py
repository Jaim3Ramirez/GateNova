from typing import Any

from fastapi import HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session


def save_or_409(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="El dato ya existe o viola una regla de la base de datos.",
        )
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="No se pudo guardar el registro.",
        )


def paginated_response(
    items: list[Any],
    total: int,
    page: int,
    page_size: int,
    schema: type[BaseModel],
) -> dict[str, Any]:
    return {
        "items": [
            schema.model_validate(item).model_dump(mode="json") for item in items
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": (total + page_size - 1) // page_size,
    }


def pagination_params(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
) -> tuple[int, int]:
    return page, page_size


