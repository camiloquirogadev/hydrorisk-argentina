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
from normalize import normalize_field, clamp


def _load() -> pd.DataFrame:
    static = pd.read_sql("SELECT * FROM department_static_factors", engine)
    weather = pd.read_sql(
        "SELECT DISTINCT ON (department_id) department_id, rain_72h_mm, "
        "rain_forecast_mm FROM weather_by_department "
        "ORDER BY department_id, observed_at DESC",
        engine,
    )
    return static.merge(weather, on="department_id", how="left")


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
        rain = normalize_field(r.get("rain_72h_mm"), config.NORM["rain_72h_mm"])
        hand = normalize_field(r.get("hand_mean"), config.NORM["hand_mean"])
        waterway = normalize_field(r.get("pct_area_near_water"), config.NORM["pct_area_near_water"])
        slope = normalize_field(r.get("slope_mean"), config.NORM["slope_mean"])
        exposure = float(r["exposure_score"])

        scores = {"rain": rain, "hand": hand, "waterway": waterway,
                  "slope": slope, "exposure": exposure}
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
            "sources": {"rain": "open-meteo", "hand": "Copernicus GLO-90 + IGN",
                        "waterway": "IGN", "slope": "Copernicus GLO-90",
                        "exposure": "WorldPop 2020"},
            "note": "Índice orientativo sin calibrar. No reemplaza alertas oficiales.",
        }

        rows.append({
            "department_id": int(r["department_id"]),
            "calculated_at": now,
            "rain_score": rain, "hand_score": hand, "waterway_score": waterway,
            "slope_score": slope, "exposure_score": exposure,
            "total_score": total, "risk_level": config.classify(total),
            "explanation": json.dumps(explanation, ensure_ascii=False),
            "model_version": config.MODEL_VERSION,
        })

    with connection() as conn:
        conn.execute(text(
            "INSERT INTO risk_assessments (department_id, calculated_at, rain_score, "
            "hand_score, waterway_score, slope_score, exposure_score, total_score, "
            "risk_level, explanation, model_version) VALUES "
            "(:department_id, :calculated_at, :rain_score, :hand_score, :waterway_score, "
            ":slope_score, :exposure_score, :total_score, :risk_level, "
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
