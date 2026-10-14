from fastapi import APIRouter, Query
from sqlalchemy import text

from ..db import get_engine
from ..schemas import DataSource

router = APIRouter(prefix="/api", tags=["meta"])


@router.get("/data-sources", response_model=list[DataSource])
def data_sources():
    sql = text("SELECT name, url, type, license, refresh_frequency FROM data_sources")
    with get_engine().connect() as conn:
        return [dict(row) for row in conn.execute(sql).mappings()]


@router.get("/ingestion-runs")
def ingestion_runs(limit: int = Query(20, ge=1, le=100)):
    # Sin error_message: puede traer detalles internos (host, usuario de la
    # base). El detalle queda en la tabla, no en la API pública.
    sql = text("""
        SELECT source, started_at, finished_at, status, records_saved
        FROM ingestion_runs ORDER BY started_at DESC LIMIT :limit
    """)
    with get_engine().connect() as conn:
        return [dict(row) for row in conn.execute(sql, {"limit": limit}).mappings()]
