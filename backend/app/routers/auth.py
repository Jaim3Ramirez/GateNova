from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..core.security import verify_password

router = APIRouter(prefix="/api", tags=["Autenticación"])


@router.post("/login")
def login(data: schemas.LoginRequest, db: Session = Depends(get_db)):
    username = data.username.strip()
    user = (
        db.scalar(
            select(models.User).where(
                func.lower(models.User.username) == username.lower(),
                models.User.role == "admin",
            )
        )
        if username
        else None
    )
    if (
        not user
        or not user.password_hash
        or not verify_password(data.password, user.password_hash)
    ):
        raise HTTPException(
            status_code=401,
            detail="Usuario o contraseña incorrectos.",
        )
    return {"authenticated": True, "username": user.username}
