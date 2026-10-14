"""Etapa 2: factores estáticos por departamento -> data/static_factors.csv.

Para cada departamento calcula, sobre el DEM Copernicus GLO-90 y la red hídrica
del IGN:
- elevation_mean, slope_mean (grados)
- hand_mean: altura sobre el drenaje siguiendo la dirección de flujo D8
- pct_depression: % del área en depresiones de más de DEPRESSION_M metros
  (donde el agua se acumula y no escurre: anegamiento)
- pct_area_near_water: % del área a menos de NEAR_WATER_BUFFER_M de un río,
  con el buffer medido en POSGAR 2007 de la faja del departamento
- drainage_density: km de ríos / km2
- population_exposed: suma de WorldPop 2020
- bio12_mm: precipitación media anual (WorldClim 2.1), para relativizar la
  lluvia del día al clima de cada lugar

Hidrología (pysheds), por departamento con un margen alrededor:
1. Relleno de depresiones del DEM. La diferencia entre el DEM relleno y el
   original es la profundidad de cada depresión -> pct_depression.
2. Resolución de zonas planas y dirección de flujo D8 (cada celda drena hacia
   la vecina de mayor pendiente, entre 8).
3. Acumulación de flujo: cuántas celdas drenan a través de cada una.
4. Red de drenaje = celdas con más de STREAM_KM2 de área aportante, más los
   ríos permanentes del IGN (los grandes ríos traen caudal de afuera de la
   ventana y la acumulación local no alcanza a verlos).
5. HAND: desnivel entre cada celda y la celda de drenaje a la que llega
   siguiendo el flujo.

Procesa los departamentos en paralelo (WORKERS procesos), cada uno recortando
solo las teselas que lo tocan: la memoria depende del departamento más grande
y no del país entero.

    python static_factors.py              # calcula todo y escribe el CSV
    python static_factors.py --to-db      # además lo sube a department_static_factors
    python static_factors.py --vectorial  # solo recalcula proximidad y BIO12 sobre
                                          # el CSV existente (sin rehacer el D8)
"""
import math
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import geometry_mask, rasterize
from rasterio.merge import merge
from rasterstats import zonal_stats
from shapely.geometry import box

import config

# pysheds 0.5 usa np.in1d, que numpy 2.x eliminó (np.isin es el reemplazo).
if not hasattr(np, "in1d"):
    np.in1d = np.isin

from pyproj import Proj  # noqa: E402
from pysheds.grid import Grid  # noqa: E402
from pysheds.sview import Raster, ViewFinder  # noqa: E402

# Margen alrededor de cada departamento: que el flujo y el río más cercano
# puedan estar afuera de sus límites.
MARGIN_DEG = 0.25
M_PER_DEG_LAT = 110_574.0
KM_PER_DEG_LON_EQ = 111.32
STREAM_KM2 = 50.0       # área aportante mínima para considerar una celda cauce
DEPRESSION_M = 1.0      # el DEM es de superficie (árboles, edificios): <1 m es ruido
WORKERS = 4
NODATA = -9999.0

_rivers = None  # por proceso, ver _init_worker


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


def _hydrology(dem, valid, transform, ign_rivers, cell_km2):
    """HAND por D8 y profundidad de depresiones. Devuelve (hand, depth)."""
    crs = Proj("EPSG:4326")
    vf = ViewFinder(affine=transform, shape=dem.shape, crs=crs, nodata=NODATA)
    dem_r = Raster(np.where(valid, dem, NODATA).astype("float64"), viewfinder=vf)
    grid = Grid(viewfinder=vf)

    # En pysheds 0.5, fill_pits ya rellena las depresiones completas; se
    # encadena fill_depressions igual por si una versión futura lo separa.
    filled = grid.fill_depressions(grid.fill_pits(dem_r))
    depth = np.asarray(filled, dtype="float64") - np.asarray(dem_r, dtype="float64")
    depth[~valid] = np.nan

    fdir = grid.flowdir(grid.resolve_flats(filled))
    acc = np.asarray(grid.accumulation(fdir))
    streams = ((acc * cell_km2) > STREAM_KM2) | ign_rivers
    streams &= valid
    if not streams.any():
        return None, depth

    mask_vf = ViewFinder(affine=transform, shape=dem.shape, crs=crs, nodata=False)
    hand = np.asarray(grid.compute_hand(fdir, dem_r, Raster(streams, viewfinder=mask_vf)),
                      dtype="float64")
    hand[~valid | (hand == NODATA)] = np.nan
    return hand, depth


def _factors(geom, rivers):
    minx, miny, maxx, maxy = geom.bounds
    bounds = (minx - MARGIN_DEG, miny - MARGIN_DEG, maxx + MARGIN_DEG, maxy + MARGIN_DEG)
    win = _dem_window(bounds)
    if win is None:
        return {}
    dem, transform = win
    rows = dem.shape[0]
    valid = np.isfinite(dem)

    # Tamaño de celda en metros (la longitud se achica con la latitud).
    lat_c = transform.f + transform.e * (np.arange(rows) + 0.5)
    coslat = np.cos(np.radians(lat_c))[:, None]
    dy = abs(transform.e) * M_PER_DEG_LAT
    dx = transform.a * M_PER_DEG_LAT * coslat
    cell_km2 = (dy / 1000) * (transform.a * KM_PER_DEG_LON_EQ * coslat)

    inside = geometry_mask([geom], out_shape=dem.shape, transform=transform, invert=True)
    inside &= valid
    if not inside.any():
        return {}

    gy = np.gradient(dem, axis=0) / dy
    gx = np.gradient(dem, axis=1) / dx
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))

    near = rivers.cx[bounds[0]:bounds[2], bounds[1]:bounds[3]]
    if near.empty:
        ign = np.zeros(dem.shape, dtype=bool)
    else:
        ign = rasterize(((g, 1) for g in near.geometry), out_shape=dem.shape,
                        transform=transform, fill=0, dtype="uint8",
                        all_touched=True).astype(bool) & valid

    hand, depth = _hydrology(dem, valid, transform, ign, cell_km2)

    out = {
        "elevation_mean": float(np.nanmean(dem[inside])),
        "slope_mean": float(np.nanmean(slope[inside])),
        "hand_mean": float(np.nanmean(hand[inside])) if hand is not None
        and np.isfinite(hand[inside]).any() else None,
        "pct_depression": float(100.0 * (depth[inside] > DEPRESSION_M).mean()),
    }

    return out


def posgar_faja_epsg(lon: float) -> int:
    """EPSG de POSGAR 2007 para la faja que corresponde a una longitud.

    Fajas Gauss-Krüger de 3° de ancho: la 1 tiene meridiano central -72° y la
    7, -54° (EPSG 5343 a 5349). Fuera de ese rango se usa la faja más cercana.
    """
    faja = min(7, max(1, round((lon + 72) / 3) + 1))
    return 5342 + faja


def near_water_posgar(deps: gpd.GeoDataFrame, rivers: gpd.GeoDataFrame) -> pd.Series:
    """% del área de cada depto a menos de NEAR_WATER_BUFFER_M de un río.

    El buffer se mide en metros en POSGAR 2007 de la faja del departamento
    (Transversa de Mercator: distancias casi exactas dentro de la faja).
    """
    m = config.NEAR_WATER_BUFFER_M / 100_000 * 2  # margen en grados, holgado
    sindex = rivers.sindex
    out = {}
    for dep in deps.itertuples():
        geom = dep.geometry
        minx, miny, maxx, maxy = geom.bounds
        idx = sindex.query(box(minx - m, miny - m, maxx + m, maxy + m))
        if len(idx) == 0:
            out[dep.id] = 0.0
            continue
        epsg = posgar_faja_epsg(geom.centroid.x)
        d = gpd.GeoSeries([geom], crs=config.CRS_WGS84).to_crs(epsg).iloc[0]
        near = rivers.iloc[idx].geometry.to_crs(epsg).buffer(
            config.NEAR_WATER_BUFFER_M, resolution=4).union_all()
        out[dep.id] = 100.0 * d.intersection(near).area / d.area if d.area else 0.0
    return pd.Series(out)


def bio12_mean(deps: gpd.GeoDataFrame) -> pd.Series:
    """Precipitación media anual (mm) promedio por departamento (WorldClim)."""
    # all_touched: los departamentos chicos del AMBA tocan pocas celdas de 4,5 km.
    stats = zonal_stats(deps, str(config.BIO12_FILE), stats=["mean"], all_touched=True)
    return pd.Series([s["mean"] for s in stats], index=deps["id"].to_numpy())


def _init_worker():
    global _rivers
    warnings.filterwarnings("ignore")
    _rivers = gpd.read_file(config.WATERWAYS_FILE).to_crs(config.CRS_WGS84)


def _work(item):
    dep_id, geom = item
    try:
        return dep_id, _factors(geom, _rivers), None
    except Exception as exc:  # noqa: BLE001 — se informa y se sigue
        return dep_id, {}, f"{type(exc).__name__}: {exc}"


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
    near_water = near_water_posgar(deps, rivers)
    bio12 = bio12_mean(deps)
    del rivers, rivers_ea, pieces

    pop = zonal_stats(deps, str(config.POPULATION_FILE), stats=["sum"], nodata=-99999)

    # Los más grandes primero: así el último en terminar no es uno de 30 s.
    order = deps.geometry.area.sort_values(ascending=False).index
    items = [(deps.at[i, "id"], deps.at[i, "geometry"]) for i in order]
    factors, errors = {}, []
    with ProcessPoolExecutor(max_workers=WORKERS, initializer=_init_worker) as pool:
        for n, (dep_id, f, err) in enumerate(pool.map(_work, items, chunksize=2), 1):
            factors[dep_id] = f
            if err:
                errors.append((dep_id, err))
            if n % 25 == 0 or n == len(items):
                print(f"  {n}/{len(items)} departamentos", flush=True)
    for dep_id, err in errors:
        print(f"  ERROR {dep_id}: {err}")

    rows = []
    for i, dep in deps.iterrows():
        f = factors.get(dep["id"], {})
        prov = dep["provincia"]
        rows.append({
            "department_id": int(dep["id"]),
            "name": dep["nombre"],
            "province": prov.get("nombre") if isinstance(prov, dict) else prov,
            "hand_mean": f.get("hand_mean"),
            "pct_depression": f.get("pct_depression"),
            "drainage_density": length_km.get(dep["id"], 0.0) / area_km2[dep["id"]],
            "pct_area_near_water": near_water.get(dep["id"]),
            "elevation_mean": f.get("elevation_mean"),
            "slope_mean": f.get("slope_mean"),
            "population_exposed": pop[i]["sum"],
            "bio12_mm": bio12.get(dep["id"]),
        })

    df = pd.DataFrame(rows)
    df.to_csv(config.STATIC_FACTORS_FILE, index=False)
    print(f"Escrito {config.STATIC_FACTORS_FILE} ({len(df)} departamentos).")
    return df


def refresh_vectorial() -> pd.DataFrame:
    """Recalcula proximidad (POSGAR) y BIO12 sobre el CSV, sin rehacer el D8."""
    deps = gpd.read_file(config.DEPARTMENTS_FILE).to_crs(config.CRS_WGS84)
    deps = deps[~deps["id"].isin(config.SKIP_DEPARTMENTS)].reset_index(drop=True)
    rivers = gpd.read_file(config.WATERWAYS_FILE).to_crs(config.CRS_WGS84)
    near_water = near_water_posgar(deps, rivers)
    bio12 = bio12_mean(deps)

    df = pd.read_csv(config.STATIC_FACTORS_FILE)
    key = df["department_id"].map(lambda v: f"{int(v):05d}")
    df["pct_area_near_water"] = key.map(near_water)
    df["bio12_mm"] = key.map(bio12)
    df.to_csv(config.STATIC_FACTORS_FILE, index=False)
    print(f"Actualizado {config.STATIC_FACTORS_FILE}: proximidad POSGAR y BIO12.")
    return df


def to_db(df: pd.DataFrame):
    from sqlalchemy import text

    from db import connection

    cols = ["department_id", "hand_mean", "pct_depression", "drainage_density",
            "pct_area_near_water", "elevation_mean", "slope_mean", "population_exposed",
            "bio12_mm", "pct_urban", "woody_loss_pp"]
    records = df[cols].astype(object).where(df[cols].notna(), None).to_dict("records")
    for r in records:
        r["source"] = ("Copernicus GLO-90 (D8) / IGN / WorldPop 2020 / WorldClim 2.1 / "
                       "MapBiomas Argentina col. 2")
    with connection() as conn:
        conn.execute(text(
            "INSERT INTO department_static_factors (department_id, hand_mean, "
            "pct_depression, drainage_density, pct_area_near_water, elevation_mean, "
            "slope_mean, population_exposed, bio12_mm, pct_urban, woody_loss_pp, source, "
            "computed_at) VALUES "
            "(:department_id, :hand_mean, :pct_depression, :drainage_density, "
            ":pct_area_near_water, :elevation_mean, :slope_mean, :population_exposed, "
            ":bio12_mm, :pct_urban, :woody_loss_pp, :source, now()) "
            "ON CONFLICT (department_id) DO UPDATE SET "
            "hand_mean = EXCLUDED.hand_mean, pct_depression = EXCLUDED.pct_depression, "
            "drainage_density = EXCLUDED.drainage_density, "
            "pct_area_near_water = EXCLUDED.pct_area_near_water, "
            "elevation_mean = EXCLUDED.elevation_mean, slope_mean = EXCLUDED.slope_mean, "
            "population_exposed = EXCLUDED.population_exposed, bio12_mm = EXCLUDED.bio12_mm, "
            "pct_urban = EXCLUDED.pct_urban, woody_loss_pp = EXCLUDED.woody_loss_pp, "
            "source = EXCLUDED.source, "
            "computed_at = now()"
        ), records)
    print(f"Subidos {len(records)} departamentos a department_static_factors.")


if __name__ == "__main__":
    df = refresh_vectorial() if "--vectorial" in sys.argv else compute()
    if "--to-db" in sys.argv:
        to_db(df)
