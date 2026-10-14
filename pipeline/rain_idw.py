"""Lluvia por departamento interpolada por IDW desde una grilla de Open-Meteo.

Antes la lluvia se pedía en un solo punto por departamento (el centroide), que
en los departamentos grandes de Patagonia o del Chaco no representa nada. Acá:

1. Se arma una grilla regular de GRID_DEG grados sobre el país (solo los nodos
   que caen dentro o cerca de algún departamento): son las "estaciones".
2. Se pide a Open-Meteo la lluvia horaria de cada nodo (en lotes).
3. Para cada departamento se toman puntos de muestreo cada SAMPLE_DEG grados
   dentro del polígono y en cada uno se estima la lluvia por IDW (inverso de
   la distancia, potencia POWER, con los K nodos más cercanos).
4. La lluvia del departamento es el promedio de sus puntos de muestreo.

Solo usa numpy, shapely y httpx: corre en GitHub Actions sin GDAL.
"""
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import numpy as np
import shapely
from shapely.geometry import shape

DEPARTMENTS_GEOJSON = (Path(__file__).resolve().parent.parent
                       / "frontend" / "public" / "departamentos.geojson")
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

GRID_DEG = 0.5      # ~50 km entre nodos: ~1.100 pedidos por corrida
SAMPLE_DEG = 0.1    # ~10 km entre puntos de muestreo dentro de cada depto
POWER = 2           # IDW clásico
K = 8               # nodos vecinos que entran en cada estimación
CHUNK = 100         # nodos por pedido a Open-Meteo
# La API gratuita admite 600 pedidos por minuto (cada nodo cuenta como uno):
# un lote de 100 cada 13 s deja ~460/min, con margen.
PAUSE_S = 13
TIMEOUT = httpx.Timeout(60.0)


def load_departments(skip=("94028", "94021")):
    """{department_id (int): geometría}, sin la Antártida."""
    geo = json.loads(DEPARTMENTS_GEOJSON.read_text(encoding="utf-8"))
    return {int(f["properties"]["department_id"]): shape(f["geometry"])
            for f in geo["features"]
            if f"{int(f['properties']['department_id']):05d}" not in skip}


def grid_nodes(deps: dict) -> np.ndarray:
    """Nodos de la grilla a menos de un paso de algún departamento. (n, 2) lon/lat."""
    country = shapely.union_all(list(deps.values())).buffer(GRID_DEG)
    minx, miny, maxx, maxy = country.bounds
    xs = np.arange(np.floor(minx), maxx + GRID_DEG, GRID_DEG)
    ys = np.arange(np.floor(miny), maxy + GRID_DEG, GRID_DEG)
    gx, gy = np.meshgrid(xs, ys)
    keep = shapely.contains_xy(country, gx.ravel(), gy.ravel())
    return np.column_stack([gx.ravel()[keep], gy.ravel()[keep]])


def sample_points(geom) -> np.ndarray:
    """Puntos cada SAMPLE_DEG dentro del polígono (o su punto representativo)."""
    minx, miny, maxx, maxy = geom.bounds
    xs = np.arange(minx + SAMPLE_DEG / 2, maxx, SAMPLE_DEG)
    ys = np.arange(miny + SAMPLE_DEG / 2, maxy, SAMPLE_DEG)
    gx, gy = np.meshgrid(xs, ys)
    inside = shapely.contains_xy(geom, gx.ravel(), gy.ravel())
    if not inside.any():
        p = geom.representative_point()
        return np.array([[p.x, p.y]])
    return np.column_stack([gx.ravel()[inside], gy.ravel()[inside]])


def _split_rain(loc, now_utc):
    """(lluvia 24 h, 72 h, pronóstico 24 h) en mm, desde la serie horaria."""
    off = loc.get("utc_offset_seconds", 0)
    key = (now_utc + timedelta(seconds=off)).strftime("%Y-%m-%dT%H:00")
    times = loc["hourly"]["time"]
    precs = loc["hourly"]["precipitation"]
    b = next((i for i, t in enumerate(times) if t >= key), len(times))

    def s(a, c):
        return sum(x for x in precs[a:c] if x is not None)

    return s(max(0, b - 24), b), s(max(0, b - 72), b), s(b, b + 24)


def _get_with_retries(client: httpx.Client, url: str, params: dict, tries: int = 4):
    """GET con reintentos: cortes de red (timeouts, TLS) y límite por minuto (429).

    Desde las máquinas compartidas de GitHub Actions los cortes puntuales son
    comunes; se reintenta esperando 15, 30 y 60 s (o un minuto entero si es 429).
    """
    for attempt in range(tries):
        last = attempt == tries - 1
        try:
            r = client.get(url, params=params)
        except httpx.TransportError as exc:
            if last:
                raise
            wait = 15 * 2 ** attempt
            print(f"    corte de red ({type(exc).__name__}), reintento en {wait} s", flush=True)
            time.sleep(wait)
            continue
        if r.status_code == 429 and not last:
            print(f"    429 de Open-Meteo: {r.text[:120]!r}; reintento en 60 s", flush=True)
            time.sleep(60)  # se pasó el límite por minuto: esperar uno entero
            continue
        return r
    return r


def fetch_nodes(nodes: np.ndarray, url: str = FORECAST_URL) -> np.ndarray:
    """Lluvia (24 h, 72 h, pronóstico) por nodo. (n, 3) en mm."""
    now_utc = datetime.now(timezone.utc)
    out = np.zeros((len(nodes), 3))
    with httpx.Client(timeout=TIMEOUT) as client:
        for i in range(0, len(nodes), CHUNK):
            chunk = nodes[i:i + CHUNK]
            params = {
                "latitude": ",".join(f"{y:.3f}" for _, y in chunk),
                "longitude": ",".join(f"{x:.3f}" for x, _ in chunk),
                "hourly": "precipitation", "past_days": 3, "forecast_days": 2,
                "timezone": "auto",
            }
            t0 = time.monotonic()
            r = _get_with_retries(client, url, params)
            print(f"  lote {i // CHUNK + 1}/{-(-len(nodes) // CHUNK)}: HTTP {r.status_code} "
                  f"en {time.monotonic() - t0:.1f} s", flush=True)
            if r.status_code >= 400:
                print(f"    respuesta: {r.text[:200]!r}", flush=True)
            r.raise_for_status()
            if i + CHUNK < len(nodes):
                time.sleep(PAUSE_S)
            data = r.json()
            for j, loc in enumerate(data if isinstance(data, list) else [data]):
                out[i + j] = _split_rain(loc, now_utc)
    return out


def idw(nodes: np.ndarray, values: np.ndarray, points: np.ndarray) -> np.ndarray:
    """IDW de `values` (n, m) en `points` (p, 2). Distancia con la longitud
    escalada por el coseno de la latitud (equirectangular local)."""
    coslat = np.cos(np.radians(points[:, 1]))[:, None]
    dx = (points[:, None, 0] - nodes[None, :, 0]) * coslat
    dy = points[:, None, 1] - nodes[None, :, 1]
    d = np.hypot(dx, dy)
    k = min(K, len(nodes))
    near = np.argpartition(d, k - 1, axis=1)[:, :k]
    dk = np.take_along_axis(d, near, axis=1)
    w = 1.0 / np.maximum(dk, 1e-9) ** POWER
    w[dk < 1e-9] = 1e12  # un punto que cae sobre un nodo toma su valor
    w /= w.sum(axis=1, keepdims=True)
    return np.einsum("pk,pkm->pm", w, values[near])


def rain_by_department(deps: dict | None = None, url: str = FORECAST_URL) -> dict:
    """{department_id: (lluvia 24 h, 72 h, pronóstico 24 h)} por IDW."""
    deps = deps or load_departments()
    nodes = grid_nodes(deps)
    print(f"Grilla IDW: {len(nodes)} nodos cada {GRID_DEG}°", flush=True)
    values = fetch_nodes(nodes, url)
    return {dep_id: tuple(round(float(v), 2) for v in idw(nodes, values, sample_points(g)).mean(axis=0))
            for dep_id, g in deps.items()}
