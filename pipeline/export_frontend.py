"""Exporta la susceptibilidad geográfica a frontend/public/ para el visor.

Lee data/static_factors.csv (salida de static_factors.py) y arma, por
departamento, el puntaje combinado de los factores estáticos (HAND, anegamiento,
proximidad a ríos, pendiente y exposición) con los mismos pesos y normalizaciones que
compute_index.py, pero sin la lluvia. Es la parte del índice que no cambia día
a día, así que el visor la puede mostrar sin backend.

    python export_frontend.py
"""
import json
import math
from datetime import date
from pathlib import Path

import geopandas as gpd
import pandas as pd

import config
from normalize import clamp, landcover_score, normalize_field

OUT_FILE = Path(__file__).resolve().parent.parent / "frontend" / "public" / "geo-susceptibility.json"
STATIC = ["hand", "waterway", "slope", "exposure", "ponding", "landcover"]


def _num(v, nd=1):
    return None if v is None or (isinstance(v, float) and math.isnan(v)) else round(float(v), nd)


def main():
    df = pd.read_csv(config.STATIC_FACTORS_FILE)
    df = df[~df["department_id"].map(lambda v: f"{int(v):05d}").isin(config.SKIP_DEPARTMENTS)]
    df = df.reset_index(drop=True)
    # Punto representativo (siempre dentro del polígono) para los símbolos
    # proporcionales de población.
    deps = gpd.read_file(config.DEPARTMENTS_FILE)
    points = {int(i): g.representative_point() for i, g in zip(deps["id"], deps.geometry)}
    exposure = df["population_exposed"].rank(pct=True) * 100.0

    departments = {}
    for i, r in df.iterrows():
        scores = {
            "hand": normalize_field(_num(r.hand_mean, 3), config.NORM["hand_mean"]),
            "waterway": normalize_field(_num(r.pct_area_near_water, 3),
                                        config.NORM["pct_area_near_water"]),
            "slope": normalize_field(_num(r.slope_mean, 3), config.NORM["slope_mean"]),
            "exposure": _num(exposure[i], 3),
            "ponding": normalize_field(_num(r.pct_depression, 3),
                                       config.NORM["pct_depression"]),
            "landcover": landcover_score(_num(r.get("pct_urban"), 3),
                                         _num(r.get("woody_loss_pp"), 3), config.NORM),
        }
        present = {k: v for k, v in scores.items() if v is not None}
        wsum = sum(config.WEIGHTS[k] for k in present)
        score = clamp(sum(v * config.WEIGHTS[k] for k, v in present.items()) / wsum) if wsum else None

        pt = points.get(int(r.department_id))
        departments[str(int(r.department_id))] = {
            "score": _num(score),
            "pt": [round(pt.x, 4), round(pt.y, 4)] if pt is not None else None,
            "scores": {k: _num(v) for k, v in scores.items()},
            "missing": [k for k in STATIC if scores[k] is None],
            "raw": {
                "hand_m": _num(r.hand_mean),
                "near_water_pct": _num(r.pct_area_near_water),
                "depression_pct": _num(r.pct_depression),
                "urban_pct": _num(r.get("pct_urban")),
                "woody_loss_pp": _num(r.get("woody_loss_pp")),
                "slope_deg": _num(r.slope_mean, 2),
                "elevation_m": _num(r.elevation_mean, 0),
                "population": _num(r.population_exposed, 0),
            },
        }

    OUT_FILE.write_text(json.dumps({
        "generated": date.today().isoformat(),
        "model_version": config.MODEL_VERSION,
        "weights": {k: config.WEIGHTS[k] for k in STATIC},
        "sources": {"dem": "Copernicus GLO-90 (D8)", "rivers": "IGN",
                    "population": "WorldPop 2020",
                    "landcover": "MapBiomas Argentina col. 2"},
        "departments": departments,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Escrito {OUT_FILE} ({len(departments)} departamentos).")


if __name__ == "__main__":
    main()
