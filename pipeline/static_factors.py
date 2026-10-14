"""Etapa 2: factores estáticos por departamento -> data/static_factors.csv.

Para cada departamento calcula, sobre el DEM Copernicus GLO-90 y la red hídrica
del IGN:
- elevation_mean, slope_mean (grados)
- hand_mean: altura sobre el curso de agua más cercano (proxy euclídeo)
- pct_area_near_water: % del área a menos de NEAR_WATER_BUFFER_M de un río
- drainage_density: km de ríos / km2
- population_exposed: suma de WorldPop 2020

Procesa un departamento por vez, recortando solo las teselas que lo tocan, así
la memoria depende del departamento más grande y no del país entero.

El HAND es un proxy: elevación menos la del río más cercano en línea recta, no
siguiendo la red de flujo. Con ruteo real (pysheds/WhiteboxTools) sería más
fiel; queda como mejora. Ver docs/limitations.md.

    python static_factors.py           # calcula y escribe el CSV
    python static_factors.py --to-db   # además lo sube a department_static_factors
"""
import math
import sys

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import geometry_mask, rasterize
from rasterio.merge import merge
from rasterstats import zonal_stats
from scipy.ndimage import distance_transform_edt
from shapely.geometry import box

import config

# Margen alrededor de cada departamento para encontrar el río más cercano
# aunque esté afuera de sus límites.
MARGIN_DEG = 0.25
M_PER_DEG_LAT = 110_574.0


def _tiles_for(bounds):
    minx, miny, maxx, maxy = bounds
    paths = []
    for lat in range(math.floor(miny), math.ceil(maxy)):
        for lon in range(math.floor(minx), math.ceil(maxx)):
            ns = f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}_00"
            ew = f"{'E' if lon >= 0 else 'W'}{abs(lon):03d}_00"
            p = config.DEM_TILES_DIR / f"Copernicus_DSM_COG_30_{ns}_{ew}_DEM.tif"
            if p.exists():
                paths.append(p)
    return paths


def _dem_window(bounds):
    """Mosaico del DEM recortado a `bounds`. Devuelve (dem, transform) o None."""
    paths = _tiles_for(bounds)
    if not paths:
        return None
    srcs = [rasterio.open(p) for p in paths]
    try:
        # Las teselas más australes son más angostas en longitud; se toma la
        # resolución más fina para no perder detalle al unirlas.
        res = (min(s.res[0] for s in srcs), min(s.res[1] for s in srcs))
        dem, transform = merge(srcs, bounds=bounds, res=res, nodata=np.nan,
                               dtype="float32")
    finally:
        for s in srcs:
            s.close()
    return dem[0], transform


def _factors(geom, rivers):
    minx, miny, maxx, maxy = geom.bounds
    bounds = (minx - MARGIN_DEG, miny - MARGIN_DEG, maxx + MARGIN_DEG, maxy + MARGIN_DEG)
    win = _dem_window(bounds)
    if win is None:
        return {}
    dem, transform = win
    rows, cols = dem.shape

    # Tamaño de celda en metros (la longitud se achica con la latitud).
    lat_c = transform.f + transform.e * (np.arange(rows) + 0.5)
    dy = abs(transform.e) * M_PER_DEG_LAT
    dx = transform.a * M_PER_DEG_LAT * np.cos(np.radians(lat_c))[:, None]

    inside = geometry_mask([geom], out_shape=dem.shape, transform=transform, invert=True)
    inside &= np.isfinite(dem)
    if not inside.any():
        return {}

    gy = np.gradient(dem, axis=0) / dy
    gx = np.gradient(dem, axis=1) / dx
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))

    out = {
        "elevation_mean": float(np.nanmean(dem[inside])),
        "slope_mean": float(np.nanmean(slope[inside])),
    }

    near = rivers.cx[bounds[0]:bounds[2], bounds[1]:bounds[3]]
    if near.empty:
        # Sin ríos permanentes en el entorno (zonas áridas): no hay drenaje cerca.
        out.update(hand_mean=None, pct_area_near_water=0.0)
        return out

    drainage = rasterize(((g, 1) for g in near.geometry), out_shape=dem.shape,
                         transform=transform, fill=0, dtype="uint8", all_touched=True)
    drainage &= np.isfinite(dem).astype("uint8")
    if not drainage.any():
        out.update(hand_mean=None, pct_area_near_water=0.0)
        return out

    dx_mean = float(np.mean(dx))
    dist, (iy, ix) = distance_transform_edt(drainage == 0, sampling=(dy, dx_mean),
                                            return_indices=True)
    hand = np.clip(dem - dem[iy, ix], 0, None)
    out["hand_mean"] = float(np.nanmean(hand[inside]))
    out["pct_area_near_water"] = float(
        100.0 * (dist[inside] <= config.NEAR_WATER_BUFFER_M).mean()
    )
    return out


def compute() -> pd.DataFrame:
    deps = gpd.read_file(config.DEPARTMENTS_FILE).to_crs(config.CRS_WGS84)
    deps = deps[~deps["id"].isin(config.SKIP_DEPARTMENTS)].reset_index(drop=True)
    rivers = gpd.read_file(config.WATERWAYS_FILE).to_crs(config.CRS_WGS84)

    # Densidad de drenaje en proyección equal-area (km de río / km2).
    deps_ea = deps.to_crs(config.CRS_EQUAL_AREA)
    rivers_ea = rivers.to_crs(config.CRS_EQUAL_AREA)
    pieces = gpd.overlay(rivers_ea[["geometry"]], deps_ea[["id", "geometry"]],
                         how="intersection", keep_geom_type=True)
    length_km = pieces.assign(km=pieces.length / 1000).groupby("id")["km"].sum()
    area_km2 = deps_ea.set_index("id").area / 1e6

    pop = zonal_stats(deps, str(config.POPULATION_FILE), stats=["sum"], nodata=-99999)

    rows = []
    for i, dep in deps.iterrows():
        f = _factors(dep.geometry, rivers)
        rows.append({
            "department_id": int(dep["id"]),
            "name": dep["nombre"],
            "province": (dep["provincia"] or {}).get("nombre") if isinstance(dep["provincia"], dict) else dep["provincia"],
            "hand_mean": f.get("hand_mean"),
            "drainage_density": length_km.get(dep["id"], 0.0) / area_km2[dep["id"]],
            "pct_area_near_water": f.get("pct_area_near_water"),
            "elevation_mean": f.get("elevation_mean"),
            "slope_mean": f.get("slope_mean"),
            "population_exposed": pop[i]["sum"],
        })
        if (i + 1) % 25 == 0 or i + 1 == len(deps):
            print(f"  {i + 1}/{len(deps)} departamentos", flush=True)

    df = pd.DataFrame(rows)
    df.to_csv(config.STATIC_FACTORS_FILE, index=False)
    print(f"Escrito {config.STATIC_FACTORS_FILE} ({len(df)} departamentos).")
    return df


def to_db(df: pd.DataFrame):
    from sqlalchemy import text

    from db import connection

    cols = ["department_id", "hand_mean", "drainage_density", "pct_area_near_water",
            "elevation_mean", "slope_mean", "population_exposed"]
    records = df[cols].astype(object).where(df[cols].notna(), None).to_dict("records")
    for r in records:
        r["source"] = "Copernicus GLO-90 / IGN / WorldPop 2020"
    with connection() as conn:
        conn.execute(text(
            "INSERT INTO department_static_factors (department_id, hand_mean, "
            "drainage_density, pct_area_near_water, elevation_mean, slope_mean, "
            "population_exposed, source, computed_at) VALUES (:department_id, "
            ":hand_mean, :drainage_density, :pct_area_near_water, :elevation_mean, "
            ":slope_mean, :population_exposed, :source, now()) "
            "ON CONFLICT (department_id) DO UPDATE SET "
            "hand_mean = EXCLUDED.hand_mean, drainage_density = EXCLUDED.drainage_density, "
            "pct_area_near_water = EXCLUDED.pct_area_near_water, "
            "elevation_mean = EXCLUDED.elevation_mean, slope_mean = EXCLUDED.slope_mean, "
            "population_exposed = EXCLUDED.population_exposed, source = EXCLUDED.source, "
            "computed_at = now()"
        ), records)
    print(f"Subidos {len(records)} departamentos a department_static_factors.")


if __name__ == "__main__":
    df = compute()
    if "--to-db" in sys.argv:
        to_db(df)
