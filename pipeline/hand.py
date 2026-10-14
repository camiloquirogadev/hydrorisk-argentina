"""Genera un raster HAND (Height Above Nearest Drainage) desde el DEM + drenaje.

Implementación simplificada (proxy euclídeo): para cada celda, HAND = elevación
menos la elevación del curso de agua más cercano (por distancia euclídea).
Es una aproximación; el HAND "propio" requiere ruteo de flujo (WhiteboxTools o
pysheds) y queda como mejora futura. Ver docs/limitations.md.
"""
import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import rasterize
from scipy.ndimage import distance_transform_edt

import config


def compute_hand():
    with rasterio.open(config.DEM_FILE) as src:
        dem = src.read(1).astype("float32")
        profile = src.profile
        transform = src.transform
        nodata = src.nodata

    mask_valid = dem != nodata if nodata is not None else np.isfinite(dem)

    # Rasterizar la red de drenaje sobre la grilla del DEM.
    waterways = gpd.read_file(config.WATERWAYS_FILE).to_crs(profile["crs"])
    drainage = rasterize(
        ((geom, 1) for geom in waterways.geometry),
        out_shape=dem.shape,
        transform=transform,
        fill=0,
        dtype="uint8",
    )
    if drainage.sum() == 0:
        raise RuntimeError("La red de drenaje no intersecta el DEM (revisá CRS/extensión).")

    # Para cada celda, índice de la celda de drenaje más cercana.
    _, (iy, ix) = distance_transform_edt(
        drainage == 0, return_indices=True
    )
    drainage_elev = dem[iy, ix]

    hand = dem - drainage_elev
    hand[hand < 0] = 0
    hand[~mask_valid] = nodata if nodata is not None else -9999

    profile.update(dtype="float32", count=1, nodata=nodata if nodata is not None else -9999)
    with rasterio.open(config.HAND_FILE, "w", **profile) as dst:
        dst.write(hand.astype("float32"), 1)

    print(f"HAND escrito en {config.HAND_FILE}")


if __name__ == "__main__":
    compute_hand()
