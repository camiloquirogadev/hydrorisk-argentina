from fastapi import APIRouter, HTTPException
from sqlalchemy import text

from ..db import get_engine
from ..schemas import RiskDetail, RiskItem

router = APIRouter(prefix="/api/risk", tags=["risk"])


@router.get("/departments", response_model=list[RiskItem])
def risk_all():
    """Último índice de cada departamento (para el coropleta nacional)."""
    sql = text("""
        SELECT DISTINCT ON (r.department_id)
               r.department_id, d.name, d.province,
               r.total_score, r.risk_level, r.calculated_at
        FROM risk_assessments r
        JOIN departments d ON d.id = r.department_id
        ORDER BY r.department_id, r.calculated_at DESC
    """)
    with get_engine().connect() as conn:
        return [dict(row) for row in conn.execute(sql).mappings()]


@router.get("/departments/{department_id}", response_model=RiskDetail)
def risk_detail(department_id: int):
    sql = text("""
        SELECT r.department_id, d.name, d.province, r.total_score, r.risk_level,
               r.calculated_at, r.rain_score, r.hand_score, r.waterway_score,
               r.slope_score, r.exposure_score, r.explanation, r.model_version
        FROM risk_assessments r
        JOIN departments d ON d.id = r.department_id
        WHERE r.department_id = :id
        ORDER BY r.calculated_at DESC LIMIT 1
    """)
    with get_engine().connect() as conn:
        row = conn.execute(sql, {"id": department_id}).mappings().first()
    if not row:
        raise HTTPException(404, "Departamento sin índice calculado")
    return dict(row)


@router.get("/departments/{department_id}/history", response_model=list[RiskItem])
def risk_history(department_id: int, limit: int = 90):
    # Se toman las `limit` corridas más recientes, pero se devuelven de la más
    # vieja a la más nueva: una serie temporal se grafica en ese orden.
    sql = text("""
        SELECT * FROM (
            SELECT r.department_id, d.name, d.province, r.total_score,
                   r.risk_level, r.calculated_at
            FROM risk_assessments r
            JOIN departments d ON d.id = r.department_id
            WHERE r.department_id = :id
            ORDER BY r.calculated_at DESC LIMIT :limit
        ) AS ultimas
        ORDER BY calculated_at ASC
    """)
    with get_engine().connect() as conn:
        return [dict(row) for row in conn.execute(
            sql, {"id": department_id, "limit": limit}).mappings()]
