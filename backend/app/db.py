"""Conexión perezosa a PostGIS. La app arranca aunque no haya base configurada."""
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from . import config

_engine: Engine | None = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        if not config.DATABASE_URL:
            raise RuntimeError("DATABASE_URL no configurada (.env)")
        _engine = create_engine(config.DATABASE_URL, pool_pre_ping=True)
    return _engine


def db_ok() -> bool:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001
        return False
