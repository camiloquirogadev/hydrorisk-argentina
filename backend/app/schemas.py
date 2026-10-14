"""Esquemas Pydantic de respuesta."""
from datetime import datetime

from pydantic import BaseModel


class Health(BaseModel):
    status: str
    database: bool
    model_version: str


class RiskItem(BaseModel):
    department_id: int
    name: str | None = None
    province: str | None = None
    total_score: float | None = None
    risk_level: str | None = None
    calculated_at: datetime | None = None


class RiskDetail(RiskItem):
    rain_score: float | None = None
    hand_score: float | None = None
    waterway_score: float | None = None
    slope_score: float | None = None
    exposure_score: float | None = None
    explanation: dict | None = None
    model_version: str | None = None


class WeatherItem(BaseModel):
    department_id: int
    observed_at: datetime | None = None
    rain_24h_mm: float | None = None
    rain_72h_mm: float | None = None
    rain_forecast_mm: float | None = None


class DataSource(BaseModel):
    name: str
    url: str | None = None
    type: str | None = None
    license: str | None = None
    refresh_frequency: str | None = None
