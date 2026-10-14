from fastapi import APIRouter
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
def ingestion_runs(limit: int = 20):
    sql = text("""
        SELECT source, started_at, finished_at, status, records_saved, error_message
        FROM ingestion_runs ORDER BY started_at DESC LIMIT :limit
    """)
    with get_engine().connect() as conn:
        return [dict(row) for row in conn.execute(sql, {"limit": limit}).mappings()]
