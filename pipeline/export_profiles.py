"""Perfiles longitudinales de los ríos principales -> frontend/public/perfiles.json.

Para cada río marcado como principal en rios.geojson (export_rivers.py) se
reconstruye el cauce principal como un problema de redes:

1. Los tramos del IGN con ese nombre son aristas de un grafo; sus extremos,
   ajustados a una grilla de SNAP_DEG, son los nodos (los tramos no siempre
   se tocan exactamente).
2. Se toma el componente conectado más largo (muchos nombres se repiten en
   distintas provincias: hay más de mil tramos "Río Colorado").
3. El cauce principal es el camino más largo del componente: dos búsquedas
   de Dijkstra (desde cualquier nodo al más lejano, y desde ahí al más lejano
   otra vez). En ríos trenzados como el Paraná evita perderse entre brazos.

Sobre ese cauce se muestrea el DEM Copernicus GLO-90 cada STEP_KM y se orienta
de la naciente (punto más alto) a la desembocadura.

Ojo: el DEM es de superficie; sobre ríos anchos mide el espejo de agua y en
cañadones angostos puede tomar la ladera. Para un perfil a escala de cientos
de km alcanza; no sirve para pendientes locales.

    python export_profiles.py
"""
import heapq
import json
import math
import re
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from shapely.geometry import LineString
from shapely.ops import transform
from pyproj import Transformer

import config

PUBLIC = Path(__file__).resolve().parent.parent / "frontend" / "public"
STEP_KM = 1.0
MAX_POINTS = 400   # se submuestrea para que el archivo quede liviano
SNAP_DEG = 0.003   # ~300 m: tolerancia para unir extremos de tramos


def _tile(lon: float, lat: float) -> Path:
    la, lo = math.floor(lat), math.floor(lon)
    ns = f"{'N' if la >= 0 else 'S'}{abs(la):02d}_00"
    ew = f"{'E' if lo >= 0 else 'W'}{abs(lo):03d}_00"
    return config.DEM_TILES_DIR / f"Copernicus_DSM_COG_30_{ns}_{ew}_DEM.tif"


def _sample(points: list[tuple[float, float]]) -> np.ndarray:
    """Elevación del DEM en cada punto (lon, lat), agrupando por tesela."""
    out = np.full(len(points), np.nan)
    by_tile: dict[Path, list[int]] = {}
    for i, (x, y) in enumerate(points):
        by_tile.setdefault(_tile(x, y), []).append(i)
    for path, idx in by_tile.items():
        if not path.exists():
            continue
        with rasterio.open(path) as src:
            vals = [v[0] for v in src.sample([points[i] for i in idx])]
            nod = src.nodata
        for i, v in zip(idx, vals):
            out[i] = np.nan if nod is not None and v == nod else float(v)
    return out


def _key(x, y):
    return (round(x / SNAP_DEG), round(y / SNAP_DEG))


def _dijkstra(adj, src):
    dist, prev = {src: 0.0}, {}
    heap = [(0.0, src)]
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u]:
            continue
        for v, w, edge in adj[u]:
            nd = d + w
            if nd < dist.get(v, math.inf):
                dist[v], prev[v] = nd, (u, edge)
                heapq.heappush(heap, (nd, v))
    return dist, prev


def main_channel(lines: list[LineString]) -> LineString | None:
    """Camino más largo del componente conectado más largo de la red."""
    to_m = Transformer.from_crs("EPSG:4326", config.CRS_EQUAL_AREA, always_xy=True).transform
    adj: dict = {}
    for i, ln in enumerate(lines):
        a, b = _key(*ln.coords[0]), _key(*ln.coords[-1])
        if a == b:
            continue
        w = transform(to_m, ln).length
        adj.setdefault(a, []).append((b, w, (i, False)))
        adj.setdefault(b, []).append((a, w, (i, True)))
    if not adj:
        return None

    # Componentes conectados y el de mayor largo total.
    seen, best, best_len = set(), None, -1.0
    for start in adj:
        if start in seen:
            continue
        comp, stack, total = [], [start], 0.0
        seen.add(start)
        while stack:
            u = stack.pop()
            comp.append(u)
            for v, w, _ in adj[u]:
                total += w
                if v not in seen:
                    seen.add(v)
                    stack.append(v)
        if total > best_len:
            best, best_len = comp, total

    d1, _ = _dijkstra(adj, best[0])
    a = max(d1, key=d1.get)
    d2, prev = _dijkstra(adj, a)
    b = max(d2, key=d2.get)

    coords, node = [], b
    while node != a:
        node_prev, (i, reverse) = prev[node]
        seg = list(lines[i].coords)
        # El tramo se recorre de node_prev a node.
        if _key(*seg[0]) != node_prev:
            seg = seg[::-1]
        coords = seg + coords[1:] if coords else seg
        node = node_prev
    return LineString(coords) if len(coords) >= 2 else None


def _clean(s: str) -> str:
    s = re.sub(r"\s+", " ", (s or "").strip())
    return s.replace("Rïo", "Río").replace("PLata", "Plata")


def main():
    rivers = json.loads((PUBLIC / "rios.geojson").read_text(encoding="utf-8"))
    majors = {f["properties"]["name"] for f in rivers["features"] if f["properties"]["major"]}
    raw = gpd.read_file(config.WATERWAYS_FILE).to_crs(config.CRS_WGS84)
    raw["name"] = raw["fna"].fillna("").map(_clean)
    raw = raw[raw["name"].isin(majors)].explode(index_parts=False)

    to_m = Transformer.from_crs("EPSG:4326", config.CRS_EQUAL_AREA, always_xy=True).transform
    to_deg = Transformer.from_crs(config.CRS_EQUAL_AREA, "EPSG:4326", always_xy=True).transform

    profiles = {}
    for name, grp in raw.groupby("name"):
        if name == "Río de la Plata":  # estuario: su "perfil" es el nivel del mar
            continue
        channel = main_channel(list(grp.geometry))
        if channel is None:
            continue
        line_m = transform(to_m, channel)
        length_km = line_m.length / 1000
        n = max(2, int(length_km / STEP_KM) + 1)
        dists = np.linspace(0, line_m.length, n)
        pts_m = [line_m.interpolate(d) for d in dists]
        pts = [to_deg(p.x, p.y) for p in pts_m]
        elev = _sample(pts)
        if np.isnan(elev).all():
            continue

        # De la naciente a la desembocadura: el extremo más alto va primero.
        head = np.nanmean(elev[: max(1, n // 20)])
        tail = np.nanmean(elev[-max(1, n // 20):])
        if tail > head:
            elev, pts = elev[::-1], pts[::-1]

        keep = np.unique(np.linspace(0, n - 1, min(n, MAX_POINTS)).round().astype(int))
        profiles[name] = {
            "length_km": round(length_km, 1),
            "km": [round(float(dists[i]) / 1000, 1) for i in keep],
            "m": [None if np.isnan(elev[i]) else round(float(elev[i]), 1) for i in keep],
            "start": [round(pts[0][0], 4), round(pts[0][1], 4)],
            "end": [round(pts[-1][0], 4), round(pts[-1][1], 4)],
        }
        print(f"  {name}: {length_km:.0f} km, {np.nanmax(elev):.0f} → {np.nanmin(elev):.0f} m")

    out = PUBLIC / "perfiles.json"
    out.write_text(json.dumps(profiles, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Escrito {out} ({len(profiles)} ríos, {out.stat().st_size / 1e3:.0f} KB).")


if __name__ == "__main__":
    main()
