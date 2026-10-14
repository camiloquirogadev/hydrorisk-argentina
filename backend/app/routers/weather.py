from fastapi import APIRouter, HTTPException
from sqlalchemy import text

from ..db import get_engine
from ..schemas import WeatherItem

router = APIRouter(prefix="/api/weather", tags=["weather"])


@router.get("/departments/{department_id}", response_model=WeatherItem)
def weather_detail(department_id: int):
    sql = text("""
        SELECT department_id, observed_at, rain_24h_mm, rain_72h_mm, rain_forecast_mm
        FROM weather_by_department
        WHERE department_id = :id
        ORDER BY observed_at DESC LIMIT 1
    """)
    with get_engine().connect() as conn:
        row = conn.execute(sql, {"id": department_id}).mappings().first()
    if not row:
        raise HTTPException(404, "Sin datos de clima para el departamento")
    return dict(row)
