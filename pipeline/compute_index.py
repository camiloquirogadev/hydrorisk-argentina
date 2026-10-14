"""Combina factores estáticos + clima reciente en el índice de riesgo por depto.

Lee department_static_factors y el último weather_by_department de cada depto,
normaliza cada variable, aplica los pesos y clasifica. Escribe risk_assessments.
"""
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sqlalchemy import text

import config
from db import engine, connection, start_run, finish_run
from normalize import clamp, landcover_score, normalize_field


def _load() -> pd.DataFrame:
    static = pd.read_sql("SELECT * FROM department_static_factors", engine)
    weather = pd.read_sql(
        "SELECT DISTINCT ON (department_id) department_id, rain_72h_mm, "
        "rain_forecast_mm FROM weather_by_department "
        "ORDER BY department_id, observed_at DESC",
        engine,
    )
    df = static.merge(weather, on="department_id", how="left")
    # NaN -> None: normalize_field trata None como "sin dato"; un NaN pasaría
    # por clamp() y terminaría valiendo 100.
    return df.astype(object).where(df.notna(), None)


def rain_score(rain_72h_mm, bio12_mm):
    """Lluvia de 72 h: mitad absoluta, mitad relativa al clima del lugar.

    La parte relativa mide qué fracción de la lluvia de un año normal (BIO12,
    WorldClim) cayó en 72 h. Sin BIO12 queda solo la absoluta.
    """
    if rain_72h_mm is None or pd.isna(rain_72h_mm):
        return None
    absolute = normalize_field(float(rain_72h_mm), config.NORM["rain_72h_mm"])
    if bio12_mm is None or pd.isna(bio12_mm) or bio12_mm <= 0:
        return absolute
    relative = normalize_field(100.0 * float(rain_72h_mm) / float(bio12_mm),
                               config.NORM["rain_72h_pct_annual"])
    return (absolute + relative) / 2


def _exposure_scores(population: pd.Series) -> pd.Series:
    """Normaliza exposición por percentil (evita que domine solo el AMBA)."""
    ranks = population.rank(pct=True) * 100.0
    return ranks.fillna(0.0)


def compute():
    df = _load()
    if df.empty:
        raise RuntimeError("Sin datos: corré primero static_factors.py y weather.py")

    df["exposure_score"] = _exposure_scores(df["population_exposed"])
    now = datetime.now(timezone.utc)
    rows = []

    for _, r in df.iterrows():
        rain = rain_score(r.get("rain_72h_mm"), r.get("bio12_mm"))
        hand = normalize_field(r.get("hand_mean"), config.NORM["hand_mean"])
        waterway = normalize_field(r.get("pct_area_near_water"), config.NORM["pct_area_near_water"])
        slope = normalize_field(r.get("slope_mean"), config.NORM["slope_mean"])
        ponding = normalize_field(r.get("pct_depression"), config.NORM["pct_depression"])
        landcover = landcover_score(r.get("pct_urban"), r.get("woody_loss_pp"), config.NORM)
        exposure = float(r["exposure_score"])

        scores = {"rain": rain, "hand": hand, "waterway": waterway,
                  "slope": slope, "exposure": exposure, "ponding": ponding,
                  "landcover": landcover}
        missing = [k for k, v in scores.items() if v is None]

        # Peso re-normalizado sobre las variables presentes.
        present = {k: v for k, v in scores.items() if v is not None}
        wsum = sum(config.WEIGHTS[k] for k in present)
        total = sum(present[k] * config.WEIGHTS[k] for k in present) / wsum if wsum else 0.0
        total = round(clamp(total), 1)

        explanation = {
            "scores": {k: (round(v, 1) if v is not None else None) for k, v in scores.items()},
            "weights": config.WEIGHTS,
            "missing": missing,
            "confidence": "baja" if len(missing) >= 2 else "media",
            "sources": {"rain": "open-meteo + WorldClim 2.1 (BIO12)", "hand": "Copernicus GLO-90 (D8) + IGN",
                        "waterway": "IGN", "slope": "Copernicus GLO-90",
                        "exposure": "WorldPop 2020",
                        "ponding": "Copernicus GLO-90 (depresiones)",
                        "landcover": "MapBiomas Argentina col. 2 (1985-2024)"},
            "note": "Índice orientativo sin calibrar. No reemplaza alertas oficiales.",
        }

        rows.append({
            "department_id": int(r["department_id"]),
            "calculated_at": now,
            "rain_score": rain, "hand_score": hand, "waterway_score": waterway,
            "slope_score": slope, "exposure_score": exposure, "ponding_score": ponding,
            "landcover_score": landcover,
            "total_score": total, "risk_level": config.classify(total),
            "explanation": json.dumps(explanation, ensure_ascii=False),
            "model_version": config.MODEL_VERSION,
        })

    with connection() as conn:
        conn.execute(text(
            "INSERT INTO risk_assessments (department_id, calculated_at, rain_score, "
            "hand_score, waterway_score, slope_score, exposure_score, ponding_score, "
            "landcover_score, "
            "total_score, risk_level, explanation, model_version) VALUES "
            "(:department_id, :calculated_at, :rain_score, :hand_score, :waterway_score, "
            ":slope_score, :exposure_score, :ponding_score, :landcover_score, "
            ":total_score, :risk_level, "
            "cast(:explanation as jsonb), :model_version)"
        ), rows)
    return len(rows)


if __name__ == "__main__":
    run_id = start_run("compute_index")
    try:
        n = compute()
        print(f"Índice calculado para {n} departamentos (modelo {config.MODEL_VERSION}).")
        finish_run(run_id, "success", received=n, saved=n)
    except Exception as exc:  # noqa: BLE001
        finish_run(run_id, "error", error=str(exc))
        raise
