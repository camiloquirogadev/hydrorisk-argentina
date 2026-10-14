"""Etapa 1: índice real basado SOLO en lluvia (Open-Meteo), sin descargas.

Consulta lluvia por centroide de departamento (en lotes), guarda las
observaciones y calcula un índice con la lluvia real; los demás factores se
marcan como "datos insuficientes" (confianza baja). Reemplaza los puntajes de
ejemplo por dato real medible. La Etapa 2 (DEM, población) completa el resto.

No usa geopandas/pandas: solo httpx + SQLAlchemy + PostGIS.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import create_engine, text

import config  # carga .env y expone NORM, WEIGHTS, classify, MODEL_VERSION
from normalize import normalize_field

engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
FORECAST_URL = os.getenv("OPEN_METEO_FORECAST_URL", "https://api.open-meteo.com/v1/forecast")
CHUNK = 50
TIMEOUT = httpx.Timeout(40.0)


def fetch_chunk(client, coords):
    lats = ",".join(f"{lat:.4f}" for _, lat, lon in coords)
    lons = ",".join(f"{lon:.4f}" for _, lat, lon in coords)
    r = client.get(FORECAST_URL, params={
        "latitude": lats, "longitude": lons,
        "hourly": "precipitation", "past_days": 3, "forecast_days": 2,
        "timezone": "auto",
    })
    r.raise_for_status()
    data = r.json()
    return data if isinstance(data, list) else [data]


def split_rain(loc, now_utc):
    off = loc.get("utc_offset_seconds", 0)
    key = (now_utc + timedelta(seconds=off)).strftime("%Y-%m-%dT%H:00")
    times = loc["hourly"]["time"]
    precs = loc["hourly"]["precipitation"]
    b = next((i for i, t in enumerate(times) if t >= key), len(times))

    def s(a, c):
        return round(sum(x for x in precs[a:c] if x is not None), 2)

    return s(max(0, b - 24), b), s(max(0, b - 72), b), s(b, b + 24)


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
        deps = conn.execute(text(
            "SELECT id, ST_Y(centroid) AS lat, ST_X(centroid) AS lon FROM departments"
        )).all()
    coords = [(d.id, d.lat, d.lon) for d in deps]
    print(f"Departamentos: {len(coords)}")

    now_utc = datetime.now(timezone.utc)
    weather_rows, risk_rows = [], []

    with httpx.Client(timeout=TIMEOUT) as client:
        for i in range(0, len(coords), CHUNK):
            chunk = coords[i:i + CHUNK]
            locs = fetch_chunk(client, chunk)
            for (dep_id, _, _), loc in zip(chunk, locs):
                r24, r72, fc = split_rain(loc, now_utc)
                weather_rows.append({
                    "id": dep_id, "ts": now_utc, "r24": r24, "r72": r72, "fc": fc,
                })
                rain = normalize_field(r72, config.NORM["rain_72h_mm"])
                total = round(rain if rain is not None else 0.0, 1)
                missing = ["hand", "waterway", "slope", "exposure"]
                explanation = {
                    "scores": {"rain": rain, "hand": None, "waterway": None,
                               "slope": None, "exposure": None},
                    "weights": config.WEIGHTS,
                    "missing": missing,
                    "confidence": "baja",
                    "sources": {"rain": "open-meteo"},
                    "note": "Etapa 1: índice basado solo en lluvia. Factores estáticos "
                            "(HAND, pendiente, proximidad, exposición) pendientes de la Etapa 2.",
                }
                risk_rows.append({
                    "id": dep_id, "ts": now_utc, "rain": rain, "total": total,
                    "level": config.classify(total),
                    "expl": json.dumps(explanation, ensure_ascii=False),
                    "mv": config.MODEL_VERSION,
                })
            print(f"  lote {i // CHUNK + 1}: {len(risk_rows)} deptos procesados")

    with engine.begin() as conn:
        conn.execute(text(
            "INSERT INTO weather_by_department "
            "(department_id, observed_at, rain_24h_mm, rain_72h_mm, rain_forecast_mm, api_source) "
            "VALUES (:id, :ts, :r24, :r72, :fc, 'open-meteo')"
        ), weather_rows)
        # Con los factores estáticos cargados, el índice lo arma compute_index.py.
        if not weather_only:
            conn.execute(text(
                "INSERT INTO risk_assessments "
                "(department_id, calculated_at, rain_score, total_score, risk_level, explanation, model_version) "
                "VALUES (:id, :ts, :rain, :total, :level, cast(:expl as jsonb), :mv)"
            ), risk_rows)

    saved = "clima solo" if weather_only else f"{len(risk_rows)} índices"
    print(f"Listo: {len(weather_rows)} obs de clima ({saved}).")
    return len(coords), len(risk_rows)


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
