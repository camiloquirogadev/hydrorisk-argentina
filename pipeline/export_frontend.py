"""Exporta la susceptibilidad geográfica a frontend/public/ para el visor.

Lee data/static_factors.csv (salida de static_factors.py) y arma, por
departamento, el puntaje combinado de los factores estáticos (HAND, proximidad
a ríos, pendiente y exposición) con los mismos pesos y normalizaciones que
compute_index.py, pero sin la lluvia. Es la parte del índice que no cambia día
a día, así que el visor la puede mostrar sin backend.

    python export_frontend.py
"""
import json
import math
from datetime import date
from pathlib import Path

import pandas as pd

import config
from normalize import clamp, normalize_field

OUT_FILE = Path(__file__).resolve().parent.parent / "frontend" / "public" / "geo-susceptibility.json"
STATIC = ["hand", "waterway", "slope", "exposure"]


def _num(v, nd=1):
    return None if v is None or (isinstance(v, float) and math.isnan(v)) else round(float(v), nd)


def main():
    df = pd.read_csv(config.STATIC_FACTORS_FILE)
    exposure = df["population_exposed"].rank(pct=True) * 100.0

    departments = {}
    for i, r in df.iterrows():
        scores = {
            "hand": normalize_field(_num(r.hand_mean, 3), config.NORM["hand_mean"]),
            "waterway": normalize_field(_num(r.pct_area_near_water, 3),
                                        config.NORM["pct_area_near_water"]),
            "slope": normalize_field(_num(r.slope_mean, 3), config.NORM["slope_mean"]),
            "exposure": _num(exposure[i], 3),
        }
        present = {k: v for k, v in scores.items() if v is not None}
        wsum = sum(config.WEIGHTS[k] for k in present)
        score = clamp(sum(v * config.WEIGHTS[k] for k, v in present.items()) / wsum) if wsum else None

        departments[str(int(r.department_id))] = {
            "score": _num(score),
            "scores": {k: _num(v) for k, v in scores.items()},
            "missing": [k for k in STATIC if scores[k] is None],
            "raw": {
                "hand_m": _num(r.hand_mean),
                "near_water_pct": _num(r.pct_area_near_water),
                "slope_deg": _num(r.slope_mean, 2),
                "elevation_m": _num(r.elevation_mean, 0),
                "population": _num(r.population_exposed, 0),
            },
        }

    OUT_FILE.write_text(json.dumps({
        "generated": date.today().isoformat(),
        "model_version": config.MODEL_VERSION,
        "weights": {k: config.WEIGHTS[k] for k in STATIC},
        "sources": {"dem": "Copernicus GLO-90", "rivers": "IGN",
                    "population": "WorldPop 2020"},
        "departments": departments,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Escrito {OUT_FILE} ({len(departments)} departamentos).")


if __name__ == "__main__":
    main()
