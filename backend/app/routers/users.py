from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..core.security import hash_password
from ..core.dependencies import (
    paginated_response,
    pagination_params,
    save_or_409,
)
from ..services.users import read_user_roles

router = APIRouter(prefix="/api", tags=["Usuarios"])


@router.get("/users", response_model=schemas.PaginatedResponse)
def list_users(
    pagination=Depends(pagination_params),
    db: Session = Depends(get_db),
):
    page, page_size = pagination
    query = select(models.User).order_by(models.User.user_id.desc())
    total = db.scalar(select(func.count()).select_from(models.User)) or 0
    items = db.scalars(query.offset((page - 1) * page_size).limit(page_size)).all()
    return paginated_response(items, total, page, page_size, schemas.UserOut)


@router.post("/users", response_model=schemas.UserOut, status_code=201)
def create_user(data: schemas.UserCreate, db: Session = Depends(get_db)):
    allowed_roles = set(read_user_roles(db))
    if data.role not in allowed_roles:
        raise HTTPException(
            422,
            f"El rol debe coincidir con uno de los valores del tipo rol_user: "
            f"{', '.join(sorted(allowed_roles))}.",
        )
    username = data.username.strip() if data.username else None
    password = data.password
    has_credentials = username is not None or password is not None
    if data.role != "admin" and has_credentials:
        raise HTTPException(422, "Solo los administradores pueden tener credenciales.")
    if (username is None) != (password is None):
        raise HTTPException(422, "El usuario y la contraseña deben capturarse juntos.")
    try:
        password_hash = hash_password(password) if password is not None else None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    payload = data.model_dump(exclude={"username", "password"})
    payload["username"] = username
    payload["password_hash"] = password_hash
    item = models.User(**payload)
    db.add(item)
    save_or_409(db)
    db.refresh(item)
    return item


@router.put("/users/{user_id}", response_model=schemas.UserOut)
def update_user(
    user_id: int,
    data: schemas.UserUpdate,
    db: Session = Depends(get_db),
):
    item = db.get(models.User, user_id)
    if not item:
        raise HTTPException(404, "Usuario no encontrado.")

    allowed_roles = set(read_user_roles(db))
    if data.role not in allowed_roles:
        raise HTTPException(
            422,
            f"El rol debe coincidir con uno de los valores del tipo rol_user: "
            f"{', '.join(sorted(allowed_roles))}.",
        )
    payload = data.model_dump(exclude={"username", "password"})
    for key, value in payload.items():
        setattr(item, key, value)

    if data.role != "admin":
        if data.username or data.password:
            raise HTTPException(422, "Solo los administradores pueden tener credenciales.")
        item.username = None
        item.password_hash = None
    else:
        if "username" in data.model_fields_set:
            item.username = data.username.strip() if data.username else None
            if item.username is None:
                item.password_hash = None
        if data.password is not None:
            try:
                item.password_hash = hash_password(data.password)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
        if (item.username is None) != (item.password_hash is None):
            raise HTTPException(422, "El usuario y la contraseña deben capturarse juntos.")

    save_or_409(db)
    db.refresh(item)
    return item


@router.delete("/users/{user_id}", status_code=204)
def delete_user(user_id: int, db: Session = Depends(get_db)):
    item = db.get(models.User, user_id)
    if not item:
        raise HTTPException(404, "Usuario no encontrado.")
    try:
        db.delete(item)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409,
            "No se puede eliminar: el usuario tiene tarjetas o vehículos relacionados.",
        )
    return None
