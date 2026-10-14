"""Lluvia diaria por departamento (Open-Meteo, interpolada por IDW).

La lluvia sale de rain_idw.py: una grilla de nodos de Open-Meteo sobre el país,
interpolada por IDW y promediada dentro de cada departamento. Guarda las
observaciones en weather_by_department.

Con --weather-only (lo que corre a diario) solo guarda la lluvia y el índice
lo arma compute_index.py con todos los factores. Sin esa opción además guarda
un índice de respaldo basado solo en lluvia, para cuando todavía no hay
factores estáticos cargados.

No usa geopandas/pandas: solo httpx, numpy, shapely y SQLAlchemy.
"""
import json
import os
import sys
from datetime import datetime, timezone

from sqlalchemy import create_engine, text

import config  # carga .env y expone NORM, WEIGHTS, classify, MODEL_VERSION
from normalize import normalize_field
from rain_idw import rain_by_department

engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
FORECAST_URL = os.getenv("OPEN_METEO_FORECAST_URL", "https://api.open-meteo.com/v1/forecast")


def start_run(source: str) -> int:
    """Abre una corrida en ingestion_runs y devuelve su id."""
    with engine.begin() as conn:
        return conn.execute(text(
            "INSERT INTO ingestion_runs (source, started_at, status) "
            "VALUES (:s, now(), 'running') RETURNING id"
        ), {"s": source}).scalar_one()


def finish_run(run_id: int, status: str, received: int = 0,
               saved: int = 0, error: str | None = None) -> None:
    with engine.begin() as conn:
        conn.execute(text(
            "UPDATE ingestion_runs SET finished_at = now(), status = :st, "
            "records_received = :rc, records_saved = :sv, error_message = :err "
            "WHERE id = :id"
        ), {"id": run_id, "st": status, "rc": received, "sv": saved,
            "err": (error or "")[:1000] or None})


def run(weather_only: bool = False):
    with engine.connect() as conn:
        dep_ids = {r.id for r in conn.execute(text("SELECT id FROM departments"))}
    print(f"Departamentos en la base: {len(dep_ids)}")

    now_utc = datetime.now(timezone.utc)
    rain = {k: v for k, v in rain_by_department(url=FORECAST_URL).items() if k in dep_ids}

    weather_rows, risk_rows = [], []
    for dep_id, (r24, r72, fc) in rain.items():
        weather_rows.append({"id": dep_id, "ts": now_utc, "r24": r24, "r72": r72, "fc": fc})
        if weather_only:
            continue
        score = normalize_field(r72, config.NORM["rain_72h_mm"])
        total = round(score if score is not None else 0.0, 1)
        explanation = {
            "scores": {"rain": score},
            "weights": config.WEIGHTS,
            "missing": [k for k in config.WEIGHTS if k != "rain"],
            "confidence": "baja",
            "sources": {"rain": "open-meteo (IDW)"},
            "note": "Índice de respaldo basado solo en lluvia: todavía no hay "
                    "factores estáticos cargados.",
        }
        risk_rows.append({
            "id": dep_id, "ts": now_utc, "rain": score, "total": total,
            "level": config.classify(total),
            "expl": json.dumps(explanation, ensure_ascii=False),
            "mv": config.MODEL_VERSION,
        })

    with engine.begin() as conn:
        conn.execute(text(
            "INSERT INTO weather_by_department "
            "(department_id, observed_at, rain_24h_mm, rain_72h_mm, rain_forecast_mm, api_source) "
            "VALUES (:id, :ts, :r24, :r72, :fc, 'open-meteo (IDW)')"
        ), weather_rows)
        if risk_rows:
            conn.execute(text(
                "INSERT INTO risk_assessments "
                "(department_id, calculated_at, rain_score, total_score, risk_level, explanation, model_version) "
                "VALUES (:id, :ts, :rain, :total, :level, cast(:expl as jsonb), :mv)"
            ), risk_rows)

    saved = "solo clima" if weather_only else f"{len(risk_rows)} índices de respaldo"
    print(f"Listo: {len(weather_rows)} obs de clima ({saved}).")
    return len(dep_ids), len(weather_rows)


def main():
    """Envuelve la corrida para que quede registrada, salga bien o salga mal."""
    run_id = start_run("open-meteo:stage1")
    try:
        received, saved = run(weather_only="--weather-only" in sys.argv)
    except Exception as exc:  # noqa: BLE001 — se registra y se vuelve a lanzar
        finish_run(run_id, "error", error=f"{type(exc).__name__}: {exc}")
        raise
    finish_run(run_id, "success", received=received, saved=saved)


if __name__ == "__main__":
    main()
