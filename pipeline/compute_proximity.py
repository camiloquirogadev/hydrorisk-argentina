"""Etapa 2 (parte 2): factor de proximidad hídrica + recálculo del índice.

Requiere que load_rivers.py haya cargado los ríos en `waterways`.
Para cada departamento calcula la densidad de drenaje (km de cursos / km2) con
un query indexado por departamento (evita un join gigante que colgaría la base),
la normaliza y recalcula el índice combinando lluvia (Etapa 1) + proximidad.
"""
import json
import os

from sqlalchemy import create_engine, text

import config
from normalize import normalize_field, clamp

engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)

# Largo de ríos dentro del depto (geografía = metros sobre el elipsoide) y área.
DENSITY_SQL = text("""
    WITH d AS (SELECT geom FROM departments WHERE id = :id)
    SELECT
      COALESCE((
        SELECT SUM(ST_Length(ST_Intersection(w.geom, d.geom)::geography))
        FROM waterways w, d
        WHERE ST_Intersects(w.geom, d.geom)
      ), 0) / 1000.0 AS length_km,
      (SELECT ST_Area(geom::geography) FROM d) / 1e6 AS area_km2
""")


def main():
    with engine.connect() as conn:
        dep_ids = [r[0] for r in conn.execute(text("SELECT id FROM departments ORDER BY id"))]
        rain = {
            r.department_id: r.rain_72h_mm
            for r in conn.execute(text(
                "SELECT DISTINCT ON (department_id) department_id, rain_72h_mm "
                "FROM weather_by_department ORDER BY department_id, observed_at DESC"
            ))
        }

    # 1) densidad de drenaje por departamento
    density = {}
    for i, dep_id in enumerate(dep_ids, 1):
        with engine.connect() as conn:
            row = conn.execute(DENSITY_SQL, {"id": dep_id}).one()
        density[dep_id] = (row.length_km / row.area_km2) if row.area_km2 else 0.0
        if i % 50 == 0:
            print(f"  densidad calculada: {i}/{len(dep_ids)}", flush=True)

    # 2) normalización data-driven de la densidad (satura en el percentil 90)
    vals = sorted(v for v in density.values() if v > 0)
    p90 = vals[int(len(vals) * 0.9)] if vals else 1.0
    print(f"Densidad p90 = {p90:.3f} km/km2 (umbral de saturación)")

    # 3) upsert de factores estáticos + recálculo del índice
    static_rows, risk_rows = [], []
    for dep_id in dep_ids:
        dens = density[dep_id]
        waterway = clamp(dens / p90 * 100.0) if p90 else 0.0
        r72 = rain.get(dep_id)
        rain_score = normalize_field(r72, config.NORM["rain_72h_mm"])

        present = {}
        if rain_score is not None:
            present["rain"] = rain_score
        present["waterway"] = waterway
        wsum = sum(config.WEIGHTS[k] for k in present)
        total = round(clamp(sum(present[k] * config.WEIGHTS[k] for k in present) / wsum), 1)

        missing = ["hand", "slope", "exposure"]
        explanation = {
            "scores": {"rain": rain_score, "waterway": round(waterway, 1),
                       "hand": None, "slope": None, "exposure": None},
            "weights": config.WEIGHTS, "missing": missing, "confidence": "media",
            "sources": {"rain": "open-meteo", "waterway": "IGN (densidad de drenaje)"},
            "note": "Etapa 2 (parcial): lluvia + proximidad hídrica. Faltan HAND, "
                    "pendiente y exposición (DEM + población).",
        }
        static_rows.append({"id": dep_id, "dd": round(dens, 4)})
        risk_rows.append({
            "id": dep_id, "rain": rain_score, "water": round(waterway, 1),
            "total": total, "level": config.classify(total),
            "expl": json.dumps(explanation, ensure_ascii=False), "mv": config.MODEL_VERSION,
        })

    with engine.begin() as conn:
        conn.execute(text(
            "INSERT INTO department_static_factors (department_id, drainage_density, source) "
            "VALUES (:id, :dd, 'IGN') "
            "ON CONFLICT (department_id) DO UPDATE SET drainage_density = EXCLUDED.drainage_density"
        ), static_rows)
        conn.execute(text(
            "INSERT INTO risk_assessments (department_id, calculated_at, rain_score, "
            "waterway_score, total_score, risk_level, explanation, model_version) "
            "VALUES (:id, now(), :rain, :water, :total, :level, cast(:expl as jsonb), :mv)"
        ), risk_rows)

    lv = {}
    for r in risk_rows:
        lv[r["level"]] = lv.get(r["level"], 0) + 1
    print(f"Índice recalculado (lluvia + proximidad). Distribución: {lv}")


if __name__ == "__main__":
    main()
