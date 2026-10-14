"""Estadística zonal por departamento -> department_static_factors.

Calcula, para cada departamento:
- hand_mean, elevation_mean, slope_mean (zonal sobre rasters)
- population_exposed (suma zonal sobre el raster de población)
- drainage_density y pct_area_near_water (desde la red hídrica)
"""
import geopandas as gpd
import numpy as np
import rasterio
from rasterstats import zonal_stats
from sqlalchemy import text

import config
from db import engine, connection, start_run, finish_run


def _slope_from_dem() -> str:
    """Genera un raster de pendiente (grados) desde el DEM. Devuelve la ruta."""
    slope_path = config.DATA_DIR / "slope.tif"
    with rasterio.open(config.DEM_FILE) as src:
        dem = src.read(1).astype("float32")
        px, py = src.res
        profile = src.profile
    gy, gx = np.gradient(dem, py, px)
    slope = np.degrees(np.arctan(np.sqrt(gx ** 2 + gy ** 2)))
    profile.update(dtype="float32", count=1)
    with rasterio.open(slope_path, "w", **profile) as dst:
        dst.write(slope.astype("float32"), 1)
    return str(slope_path)


def _zonal_mean(departments, raster_path, key):
    stats = zonal_stats(departments, raster_path, stats=["mean"], nodata=-9999)
    return [s["mean"] for s in stats]


def compute():
    departments = gpd.read_postgis(
        "SELECT id, geom FROM departments", engine, geom_col="geom"
    )

    slope_path = _slope_from_dem()
    hand_mean = _zonal_mean(departments, str(config.HAND_FILE), "hand")
    elev_mean = _zonal_mean(departments, str(config.DEM_FILE), "elev")
    slope_mean = _zonal_mean(departments, slope_path, "slope")

    pop = zonal_stats(departments, str(config.POPULATION_FILE), stats=["sum"], nodata=-9999)
    population = [p["sum"] for p in pop]

    # Densidad de drenaje y % de área cerca de agua (en proyección equal-area).
    dep_ea = departments.to_crs(config.CRS_EQUAL_AREA)
    waterways = gpd.read_postgis(
        "SELECT geom FROM waterways", engine, geom_col="geom"
    ).to_crs(config.CRS_EQUAL_AREA)
    near = waterways.buffer(config.NEAR_WATER_BUFFER_M).union_all()

    drainage_density, pct_near = [], []
    for geom in dep_ea.geometry:
        area_km2 = geom.area / 1e6
        clipped = waterways.intersection(geom)
        length_km = clipped.length.sum() / 1000.0
        drainage_density.append(length_km / area_km2 if area_km2 else None)
        near_area = geom.intersection(near).area
        pct_near.append(100.0 * near_area / geom.area if geom.area else None)

    rows = []
    for i, dep_id in enumerate(departments["id"]):
        rows.append({
            "department_id": int(dep_id),
            "hand_mean": hand_mean[i],
            "drainage_density": drainage_density[i],
            "pct_area_near_water": pct_near[i],
            "elevation_mean": elev_mean[i],
            "slope_mean": slope_mean[i],
            "population_exposed": population[i],
            "source": "SRTM/IGN/GHSL",
        })

    with connection() as conn:
        conn.execute(text("DELETE FROM department_static_factors"))
        conn.execute(text(
            "INSERT INTO department_static_factors "
            "(department_id, hand_mean, drainage_density, pct_area_near_water, "
            " elevation_mean, slope_mean, population_exposed, source) VALUES "
            "(:department_id, :hand_mean, :drainage_density, :pct_area_near_water, "
            " :elevation_mean, :slope_mean, :population_exposed, :source)"
        ), rows)
    return len(rows)


if __name__ == "__main__":
    run_id = start_run("static_factors")
    try:
        n = compute()
        print(f"Factores estáticos calculados para {n} departamentos.")
        finish_run(run_id, "success", received=n, saved=n)
    except Exception as exc:  # noqa: BLE001
        finish_run(run_id, "error", error=str(exc))
        raise
