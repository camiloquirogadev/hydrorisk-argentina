"""Exporta los ríos permanentes del IGN a frontend/public/rios.geojson.

data/waterways.geojson (de download_stage2.py) pesa ~100 MB: 50 mil tramos
cortos. Para el visor se unen los tramos por nombre, se simplifica el trazado
y se marca cada río como principal o secundario según su largo total, así el
mapa muestra los grandes ríos a escala país y el resto al acercarse.

    python export_rivers.py
"""
import json
import re
from pathlib import Path

import geopandas as gpd
from shapely.geometry import mapping

import config

OUT_FILE = Path(__file__).resolve().parent.parent / "frontend" / "public" / "rios.geojson"
SIMPLIFY_DEG = 0.004       # ~400 m: invisible a escala de departamento
MAJOR_KM = 150             # tramo continuo con nombre más largo que esto = "principal"
DECIMALS = 4               # ~10 m


def _round(coords):
    if isinstance(coords[0], (float, int)):
        return [round(c, DECIMALS) for c in coords]
    return [_round(c) for c in coords]


def main():
    rivers = gpd.read_file(config.WATERWAYS_FILE).to_crs(config.CRS_WGS84)
    # Limpieza mínima de nombres del IGN ("Rïo  de la PLata").
    rivers["name"] = (rivers["fna"].fillna("").str.strip()
                      .map(lambda s: re.sub(r"\s+", " ", s))
                      .str.replace("Rïo", "Río").str.replace("PLata", "Plata"))
    named = rivers[rivers["name"] != ""].dissolve(by="name").reset_index()
    unnamed = rivers[rivers["name"] == ""][["name", "geometry"]]
    merged = gpd.GeoDataFrame(
        gpd.pd.concat([named[["name", "geometry"]], unnamed], ignore_index=True),
        crs=config.CRS_WGS84,
    )
    merged["geometry"] = merged.geometry.line_merge()
    # Largo del tramo continuo más largo, no la suma: nombres genéricos
    # ("Arroyo Grande", "Río Blanco") juntan ríos distintos de todo el país.
    parts = merged.to_crs(config.CRS_EQUAL_AREA).explode(index_parts=True)
    merged["km"] = (parts.length / 1000).groupby(level=0).max()
    merged["geometry"] = merged.geometry.simplify(SIMPLIFY_DEG)
    merged = merged[~merged.geometry.is_empty]

    features = []
    for r in merged.itertuples():
        geom = mapping(r.geometry)
        features.append({
            "type": "Feature",
            "properties": {
                "name": r.name or None,
                "major": bool(r.name) and r.km >= MAJOR_KM,
            },
            "geometry": {"type": geom["type"], "coordinates": _round(geom["coordinates"])},
        })

    OUT_FILE.write_text(json.dumps({"type": "FeatureCollection", "features": features},
                                   ensure_ascii=False, separators=(",", ":")),
                        encoding="utf-8")
    n_major = sum(f["properties"]["major"] for f in features)
    size_mb = OUT_FILE.stat().st_size / 1e6
    print(f"Escrito {OUT_FILE} ({len(features)} ríos, {n_major} principales, {size_mb:.1f} MB).")


if __name__ == "__main__":
    main()
