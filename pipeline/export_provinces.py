"""Arma frontend/public/provincias.geojson uniendo los departamentos del visor.

Se parte de frontend/public/departamentos.geojson (no de otra capa) para que
los bordes provinciales coincidan exactamente con los departamentales. La
provincia sale de los dos primeros dígitos del código INDEC del departamento.

    python export_provinces.py
"""
import json
from pathlib import Path

import geopandas as gpd
from shapely.geometry import MultiPolygon, Polygon, mapping

PUBLIC = Path(__file__).resolve().parent.parent / "frontend" / "public"
DECIMALS = 4
CLOSE_M = 300


def _round(coords):
    if isinstance(coords[0], (float, int)):
        return [round(c, DECIMALS) for c in coords]
    return [_round(c) for c in coords]


def _shell(geom):
    if geom.geom_type == "Polygon":
        return Polygon(geom.exterior)
    return MultiPolygon([Polygon(p.exterior) for p in geom.geoms])


def main():
    deps = gpd.read_file(PUBLIC / "departamentos.geojson")
    deps["province_id"] = deps["department_id"].astype(int) // 1000
    provs = deps.dissolve(by="province_id", aggfunc={"province": "first"}).reset_index()
    # Las rendijas entre departamentos simplificados quedan como huecos
    # internos y se dibujarían como trazos sueltos. Ninguna provincia tiene
    # huecos reales que haga falta dibujar (CABA tiene su propio polígono),
    # así que se conserva solo el contorno exterior de cada parte.
    # Las rendijas que tocan el borde no son huecos: se cierran con un buffer
    # de ida y vuelta de CLOSE_M metros en una proyección equal-area.
    ea = provs.geometry.to_crs("ESRI:102033")
    ea = ea.buffer(CLOSE_M, join_style="mitre").buffer(-CLOSE_M, join_style="mitre")
    provs["geometry"] = ea.to_crs("EPSG:4326").map(_shell).simplify(0.0005)

    features = [{
        "type": "Feature",
        "properties": {"province_id": int(r.province_id), "name": r.province},
        "geometry": {"type": (g := mapping(r.geometry))["type"],
                     "coordinates": _round(g["coordinates"])},
    } for r in provs.itertuples()]

    out = PUBLIC / "provincias.geojson"
    out.write_text(json.dumps({"type": "FeatureCollection", "features": features},
                              ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Escrito {out} ({len(features)} provincias, {out.stat().st_size / 1e3:.0f} KB).")


if __name__ == "__main__":
    main()
