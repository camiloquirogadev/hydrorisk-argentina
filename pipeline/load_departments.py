"""Carga departamentos y red hidrográfica en PostGIS desde los archivos de data/."""
import geopandas as gpd
from geoalchemy2 import Geometry
from shapely.geometry import MultiLineString, MultiPolygon

import config
from db import engine, start_run, finish_run


def _to_multipolygon(geom):
    return geom if geom.geom_type == "MultiPolygon" else MultiPolygon([geom])


def _to_multilinestring(geom):
    return geom if geom.geom_type == "MultiLineString" else MultiLineString([geom])


def load_departments():
    gdf = gpd.read_file(config.DEPARTMENTS_FILE).to_crs(config.CRS_WGS84)

    # Normalizar nombres de columnas del IGN (ajustar según el archivo real).
    rename = {"nam": "name", "fna": "name", "provincia": "province", "in1": "code"}
    gdf = gdf.rename(columns={k: v for k, v in rename.items() if k in gdf.columns})
    if "name" not in gdf.columns:
        raise ValueError(
            "No se encontró columna de nombre; revisá las columnas del GeoJSON "
            f"del IGN: {list(gdf.columns)}"
        )

    gdf["geom"] = gdf.geometry.apply(_to_multipolygon)
    gdf["centroid"] = gdf.geometry.representative_point()
    gdf["source"] = "IGN"
    gdf["id"] = range(1, len(gdf) + 1)

    out = gdf[["id", "name", "province", "code", "geom", "centroid", "source"]].copy()
    out = gpd.GeoDataFrame(out, geometry="geom", crs=config.CRS_WGS84)

    out.to_postgis(
        "departments", engine, if_exists="replace", index=False,
        dtype={
            "geom": Geometry("MULTIPOLYGON", srid=4326),
            "centroid": Geometry("POINT", srid=4326),
        },
    )
    return len(out)


def load_waterways():
    if not config.WATERWAYS_FILE.exists():
        print("waterways.geojson no encontrado, se omite.")
        return 0
    gdf = gpd.read_file(config.WATERWAYS_FILE).to_crs(config.CRS_WGS84)
    gdf["geom"] = gdf.geometry.apply(_to_multilinestring)
    gdf["name"] = gdf.get("name")
    gdf["type"] = gdf.get("type")
    gdf["source"] = "IGN"
    gdf["source_url"] = "https://www.ign.gob.ar"

    out = gpd.GeoDataFrame(
        gdf[["name", "type", "geom", "source", "source_url"]],
        geometry="geom", crs=config.CRS_WGS84,
    )
    out.to_postgis(
        "waterways", engine, if_exists="replace", index=False,
        dtype={"geom": Geometry("MULTILINESTRING", srid=4326)},
    )
    return len(out)


if __name__ == "__main__":
    run_id = start_run("load_departments")
    try:
        n_dep = load_departments()
        n_way = load_waterways()
        print(f"Departamentos: {n_dep} | Cursos de agua: {n_way}")
        finish_run(run_id, "success", received=n_dep + n_way, saved=n_dep + n_way)
    except Exception as exc:  # noqa: BLE001
        finish_run(run_id, "error", error=str(exc))
        raise
