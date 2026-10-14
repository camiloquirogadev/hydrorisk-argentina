"""Etapa 2: baja a data/ las capas que necesitan los factores estáticos.

- departamentos.geojson  límites completos (georef / datos.gob.ar), id = código INDEC
- waterways.geojson      ríos permanentes del IGN (WFS)
- dem_tiles/*.tif        Copernicus GLO-90 (90 m), solo las teselas de 1° que tocan el país
- population.tif         WorldPop 2020, 1 km, ajustado a ONU
- bio12.tif              WorldClim 2.1, precipitación media anual (BIO12), 2,5'

Es idempotente: lo que ya está bajado se saltea. No necesita la base de datos.
"""
import json
import math
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

import config

DEPARTMENTS_URL = "https://infra.datos.gob.ar/georef/departamentos.geojson"
WFS = "https://wms.ign.gob.ar/geoserver/wfs"
RIVERS_TYPE = "ign:lineas_de_aguas_continentales_perenne"
DEM_BUCKET = "https://copernicus-dem-90m.s3.amazonaws.com"
POPULATION_URL = (
    "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km_UNadj/2020/ARG/"
    "arg_ppp_2020_1km_Aggregated_UNadj.tif"
)

WORLDCLIM_URL = "https://geodata.ucdavis.edu/climate/worldclim/2_1/base/wc2.1_2.5m_bio.zip"
WORLDCLIM_MEMBER = "wc2.1_2.5m_bio_12.tif"
# Recorte a Argentina continental e insular (con margen), en grados.
ARG_BOUNDS = (-74.5, -56.0, -25.0, -21.0)

TIMEOUT = httpx.Timeout(120.0)


def _download(client: httpx.Client, url: str, dest) -> bool:
    """Baja `url` a `dest` por streaming. Devuelve False si el recurso no existe."""
    tmp = dest.with_suffix(dest.suffix + ".part")
    with client.stream("GET", url) as r:
        if r.status_code == 404:
            return False
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_bytes(1 << 20):
                f.write(chunk)
    tmp.replace(dest)
    return True


def _download_retry(client, url, dest, tries=5) -> bool:
    for attempt in range(1, tries + 1):
        try:
            return _download(client, url, dest)
        except (httpx.TransportError, httpx.HTTPStatusError):
            if attempt == tries:
                raise
            time.sleep(2 ** attempt)


def departments(client):
    if config.DEPARTMENTS_FILE.exists():
        print("departamentos.geojson: ya está.")
        return
    print("Bajando departamentos (georef)...")
    if not _download(client, DEPARTMENTS_URL, config.DEPARTMENTS_FILE):
        raise RuntimeError(f"No se encontró {DEPARTMENTS_URL}")


def rivers(client, page=2000):
    if config.WATERWAYS_FILE.exists():
        print("waterways.geojson: ya está.")
        return
    feats, start = [], 0
    while True:
        r = client.get(WFS, params={
            "service": "WFS", "version": "2.0.0", "request": "GetFeature",
            "typeNames": RIVERS_TYPE, "outputFormat": "application/json",
            "srsName": "urn:ogc:def:crs:OGC:1.3:CRS84",
            "count": page, "startIndex": start,
        })
        r.raise_for_status()
        batch = r.json().get("features", [])
        feats += [f for f in batch if f.get("geometry")]
        print(f"  ríos: {len(feats)}", flush=True)
        if len(batch) < page:
            break
        start += page
    config.WATERWAYS_FILE.write_text(
        json.dumps({"type": "FeatureCollection", "features": feats}), encoding="utf-8"
    )


def _tile_name(lat: int, lon: int) -> str:
    """Nombre Copernicus de la tesela cuya esquina inferior izquierda es (lat, lon)."""
    ns = f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}_00"
    ew = f"{'E' if lon >= 0 else 'W'}{abs(lon):03d}_00"
    return f"Copernicus_DSM_COG_30_{ns}_{ew}_DEM"


def dem_tiles(client):
    import geopandas as gpd
    from shapely.geometry import box

    deps = gpd.read_file(config.DEPARTMENTS_FILE)
    deps = deps[~deps["id"].isin(config.SKIP_DEPARTMENTS)]
    country = deps.union_all()
    available = set(client.get(f"{DEM_BUCKET}/tileList.txt").text.split())

    wanted = []
    minx, miny, maxx, maxy = country.bounds
    for lat in range(math.floor(miny), math.ceil(maxy)):
        for lon in range(math.floor(minx), math.ceil(maxx)):
            if country.intersects(box(lon, lat, lon + 1, lat + 1)):
                name = _tile_name(lat, lon)
                if name in available:  # las teselas de puro mar no existen
                    wanted.append(name)

    config.DEM_TILES_DIR.mkdir(parents=True, exist_ok=True)
    todo = [n for n in wanted if not (config.DEM_TILES_DIR / f"{n}.tif").exists()]
    print(f"DEM: {len(wanted)} teselas, faltan {len(todo)}.")

    def fetch(name):
        _download_retry(client, f"{DEM_BUCKET}/{name}/{name}.tif",
                        config.DEM_TILES_DIR / f"{name}.tif")

    with ThreadPoolExecutor(max_workers=6) as pool:
        for i, _ in enumerate(pool.map(fetch, todo), 1):
            if i % 25 == 0 or i == len(todo):
                print(f"  DEM {i}/{len(todo)}", flush=True)


def population(client):
    if config.POPULATION_FILE.exists():
        print("population.tif: ya está.")
        return
    print("Bajando población (WorldPop 2020, 1 km)...")
    if not _download(client, POPULATION_URL, config.POPULATION_FILE):
        raise RuntimeError(f"No se encontró {POPULATION_URL}")


def worldclim(client):
    """BIO12 de WorldClim 2.1: baja el zip de 19 variables y se queda con una."""
    import rasterio
    from rasterio.windows import from_bounds

    if config.BIO12_FILE.exists():
        print("bio12.tif: ya está.")
        return
    zpath = config.DATA_DIR / "wc2.1_2.5m_bio.zip"
    if not zpath.exists():
        print("Bajando WorldClim 2.1 bioclimáticas (2,5', ~660 MB)...")
        if not _download_retry(client, WORLDCLIM_URL, zpath):
            raise RuntimeError(f"No se encontró {WORLDCLIM_URL}")
    with rasterio.open(f"/vsizip/{zpath.as_posix()}/{WORLDCLIM_MEMBER}") as src:
        win = from_bounds(*ARG_BOUNDS, transform=src.transform)
        data = src.read(1, window=win)
        profile = src.profile | {
            "height": data.shape[0], "width": data.shape[1],
            "transform": src.window_transform(win), "compress": "deflate",
        }
    with rasterio.open(config.BIO12_FILE, "w", **profile) as dst:
        dst.write(data, 1)
    zpath.unlink()  # las otras 18 variables no se usan
    print(f"Escrito {config.BIO12_FILE}.")


if __name__ == "__main__":
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    steps = sys.argv[1:] or ["departments", "rivers", "dem", "population", "worldclim"]
    with httpx.Client(timeout=TIMEOUT, follow_redirects=True) as client:
        for step in steps:
            {"departments": departments, "rivers": rivers,
             "dem": dem_tiles, "population": population,
             "worldclim": worldclim}[step](client)
