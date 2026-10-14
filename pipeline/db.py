"""Conexión a PostGIS y helpers de corridas de ingesta."""
import os
from contextlib import contextmanager
from datetime import datetime, timezone

from sqlalchemy import create_engine, text

_DATABASE_URL = os.getenv("DATABASE_URL")
if not _DATABASE_URL:
    raise RuntimeError("Falta DATABASE_URL en el entorno (.env)")

engine = create_engine(_DATABASE_URL, pool_pre_ping=True)


@contextmanager
def connection():
    with engine.begin() as conn:
        yield conn


def start_run(source: str) -> int:
    """Registra el inicio de una corrida y devuelve su id."""
    with connection() as conn:
        row = conn.execute(
            text(
                "INSERT INTO ingestion_runs (source, status) "
                "VALUES (:source, 'running') RETURNING id"
            ),
            {"source": source},
        ).one()
        return row.id


def finish_run(run_id: int, status: str, received: int = 0,
               saved: int = 0, error: str | None = None) -> None:
    with connection() as conn:
        conn.execute(
            text(
                "UPDATE ingestion_runs SET finished_at = :ts, status = :status, "
                "records_received = :received, records_saved = :saved, "
                "error_message = :error WHERE id = :id"
            ),
            {
                "ts": datetime.now(timezone.utc),
                "status": status,
                "received": received,
                "saved": saved,
                "error": error,
                "id": run_id,
            },
        )
