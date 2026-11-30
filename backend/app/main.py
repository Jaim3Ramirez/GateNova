import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models
from .routers import (
    access_logs,
    access_points,
    auth,
    cards,
    dashboard,
    rfid,
    users,
    vehicles,
)
from .database import Base, engine, get_db

Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db: Session = next(get_db())
    try:
        if db.scalar(select(func.count()).select_from(models.AccessPoint)) == 0:
            db.add_all(
                [
                    models.AccessPoint(
                        name="Entrada principal",
                        location="Portón norte",
                        direction="entry",
                        status="active",
                    ),
                    models.AccessPoint(
                        name="Salida principal",
                        location="Portón norte",
                        direction="exit",
                        status="active",
                    ),
                ]
            )
            db.commit()
    finally:
        db.close()
    yield


app = FastAPI(
    title="GateNova API",
    version="1.0.0",
    lifespan=lifespan,
    description="API de administración del sistema GateNova.",
)

origin = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin, "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(rfid.router)
app.include_router(dashboard.router)
app.include_router(users.router)
app.include_router(vehicles.router)
app.include_router(cards.router)
app.include_router(access_points.router)
app.include_router(access_logs.router)
