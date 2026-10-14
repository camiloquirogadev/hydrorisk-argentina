"""Clima por departamento desde Open-Meteo (centroide de cada polígono).

Consulta lluvia acumulada reciente (24h/72h) y pronóstico. Se corre a diario.
"""
import os
from datetime import datetime, timezone

import geopandas as gpd
import httpx
from sqlalchemy import text

import config
from db import engine, connection, start_run, finish_run

FORECAST_URL = os.getenv("OPEN_METEO_FORECAST_URL", "https://api.open-meteo.com/v1/forecast")
TIMEOUT = httpx.Timeout(20.0)


def _fetch(client: httpx.Client, lat: float, lon: float) -> dict:
    resp = client.get(FORECAST_URL, params={
        "latitude": round(lat, 4),
        "longitude": round(lon, 4),
        "hourly": "precipitation",
        "past_days": 3,
        "forecast_days": 2,
        "timezone": "auto",
    })
    resp.raise_for_status()
    return resp.json()


def _sum_last_hours(precip: list[float], hours: int) -> float:
    window = [p for p in precip[-hours:] if p is not None]
    return round(sum(window), 2)


def run():
    departments = gpd.read_postgis(
        "SELECT id, centroid FROM departments", engine, geom_col="centroid"
    )
    now = datetime.now(timezone.utc)
    saved = 0

    with httpx.Client(timeout=TIMEOUT) as client, connection() as conn:
        for _, row in departments.iterrows():
            lon, lat = row.centroid.x, row.centroid.y
            try:
                data = _fetch(client, lat, lon)
            except httpx.HTTPError as exc:
                print(f"depto {row.id}: fallo Open-Meteo ({exc})")
                continue

            precip = data.get("hourly", {}).get("precipitation", []) or []
            # Separación pasado/futuro: past_days=3 -> últimas 72h son "pasado".
            past = precip[:72] if len(precip) > 72 else precip
            future = precip[72:] if len(precip) > 72 else []

            conn.execute(text(
                "INSERT INTO weather_by_department "
                "(department_id, observed_at, rain_24h_mm, rain_72h_mm, "
                " rain_forecast_mm, api_source, raw_payload) VALUES "
                "(:id, :ts, :r24, :r72, :rf, :src, :raw)"
            ), {
                "id": int(row.id),
                "ts": now,
                "r24": _sum_last_hours(past, 24),
                "r72": _sum_last_hours(past, 72),
                "rf": round(sum(p for p in future if p is not None), 2),
                "src": "open-meteo",
                "raw": None,
            })
            saved += 1
    return len(departments), saved


if __name__ == "__main__":
    run_id = start_run("weather")
    try:
        received, saved = run()
        print(f"Clima: {saved}/{received} departamentos guardados.")
        finish_run(run_id, "success", received=received, saved=saved)
    except Exception as exc:  # noqa: BLE001
        finish_run(run_id, "error", error=str(exc))
        raise
