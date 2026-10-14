"""Cobertura del suelo por departamento (MapBiomas Argentina, colección 2).

Agrega a data/static_factors.csv dos columnas:
- pct_urban: % del área en "áreas urbanas" (clase 24) en LANDCOVER_YEAR_TO.
  Suelo impermeable: el agua escurre en vez de infiltrarse.
- woody_loss_pp: pérdida de vegetación leñosa nativa entre LANDCOVER_YEAR_FROM
  y LANDCOVER_YEAR_TO, en puntos porcentuales del área del departamento
  (bosques cerrados 3, abiertos 4, inundables 6 y arbustales cerrados 66 y
  abiertos 77). Menos cobertura nativa, más escurrimiento.

Códigos: "Códigos y paleta de colores de las clases de cobertura y uso del
suelo utilizadas en la colección 2 de MapBiomas Argentina" (Leyenda_Code.pdf).

Los GeoTIFF anuales pesan ~650 MB cada uno, pero son COG con pirámide interna:
se leen a distancia, por ventana de cada departamento, en el nivel de la
pirámide de OVERVIEW_LEVEL (factor 4: píxel de ~120 m), sin bajar el archivo.

    python landcover.py
"""
import warnings
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import geometry_mask
from rasterio.windows import from_bounds

import config

URL = ("https://storage.googleapis.com/mapbiomas-public/initiatives/argentina/"
       "collection-2/coverage/argentina_coverage_{year}.tif")
LANDCOVER_YEAR_FROM = 1985
LANDCOVER_YEAR_TO = 2024
OVERVIEW_LEVEL = 1          # 0 = factor 2 (~60 m), 1 = factor 4 (~120 m)
URBAN = {24}
WOODY_NATIVE = {3, 4, 6, 66, 77}
NOT_OBSERVED = {0, 27}
THREADS = 8

ENV = {
    "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
    "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
    "GDAL_HTTP_MAX_RETRY": "4",
    "GDAL_HTTP_RETRY_DELAY": "2",
    "VSI_CACHE": "TRUE",
}


def _shares(year: int, geom) -> dict:
    """Proporción de urbano y leñoso nativo sobre el área observada del depto."""
    with rasterio.Env(**ENV), rasterio.open(f"/vsicurl/{URL.format(year=year)}",
                                            overview_level=OVERVIEW_LEVEL) as src:
        win = from_bounds(*geom.bounds, transform=src.transform).round_offsets().round_lengths()
        data = src.read(1, window=win, boundless=True, fill_value=0)
        transform = src.window_transform(win)
    inside = geometry_mask([geom], out_shape=data.shape, transform=transform,
                           invert=True, all_touched=True)
    vals = data[inside]
    observed = ~np.isin(vals, list(NOT_OBSERVED))
    n = int(observed.sum())
    if n == 0:
        return {"urban": None, "woody": None}
    vals = vals[observed]
    return {"urban": float(np.isin(vals, list(URBAN)).mean()),
            "woody": float(np.isin(vals, list(WOODY_NATIVE)).mean())}


def compute() -> pd.DataFrame:
    deps = gpd.read_file(config.DEPARTMENTS_FILE).to_crs(config.CRS_WGS84)
    deps = deps[~deps["id"].isin(config.SKIP_DEPARTMENTS)].reset_index(drop=True)

    def work(item):
        dep_id, geom = item
        try:
            a = _shares(LANDCOVER_YEAR_FROM, geom)
            b = _shares(LANDCOVER_YEAR_TO, geom)
        except Exception as exc:  # noqa: BLE001 — se informa y se sigue
            return dep_id, None, f"{type(exc).__name__}: {exc}"
        loss = None
        if a["woody"] is not None and b["woody"] is not None:
            loss = max(0.0, 100.0 * (a["woody"] - b["woody"]))
        urban = None if b["urban"] is None else 100.0 * b["urban"]
        return dep_id, {"pct_urban": urban, "woody_loss_pp": loss}, None

    items = list(zip(deps["id"], deps.geometry))
    out, errors = {}, []
    with ThreadPoolExecutor(max_workers=THREADS) as pool:
        for n, (dep_id, res, err) in enumerate(pool.map(work, items), 1):
            out[dep_id] = res or {}
            if err:
                errors.append((dep_id, err))
            if n % 50 == 0 or n == len(items):
                print(f"  {n}/{len(items)} departamentos", flush=True)
    for dep_id, err in errors:
        print(f"  ERROR {dep_id}: {err}")

    df = pd.read_csv(config.STATIC_FACTORS_FILE)
    key = df["department_id"].map(lambda v: f"{int(v):05d}")
    df["pct_urban"] = key.map(lambda k: out.get(k, {}).get("pct_urban"))
    df["woody_loss_pp"] = key.map(lambda k: out.get(k, {}).get("woody_loss_pp"))
    df.to_csv(config.STATIC_FACTORS_FILE, index=False)
    print(f"Actualizado {config.STATIC_FACTORS_FILE}: cobertura MapBiomas "
          f"{LANDCOVER_YEAR_FROM}-{LANDCOVER_YEAR_TO}.")
    return df


if __name__ == "__main__":
    warnings.filterwarnings("ignore")
    compute()
