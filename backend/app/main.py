"""HydroRisk Argentina — API REST."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import config
from .routers import health, risk, weather, meta

app = FastAPI(
    title="HydroRisk Argentina API",
    version=config.MODEL_VERSION,
    description="Índice orientativo de riesgo hídrico por departamento. "
                "Prototipo; no reemplaza sistemas oficiales de alerta.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[config.FRONTEND_ORIGIN],
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(risk.router)
app.include_router(weather.router)
app.include_router(meta.router)


@app.get("/")
def root():
    return {"name": "HydroRisk Argentina", "docs": "/docs", "health": "/health"}
