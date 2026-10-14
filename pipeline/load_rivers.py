"""Etapa 2 (parte 1): carga los ríos permanentes del IGN en PostGIS.

Descarga la capa nacional 'lineas_de_aguas_continentales_perenne' por páginas
(WFS 2.0) e inserta cada página en una sola sentencia expandiendo el JSON del
lado del servidor (jsonb_array_elements) -> pocas idas y vueltas a Supabase.
"""
import json
import os

import httpx
from sqlalchemy import create_engine, text

import config  # carga .env

engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
WFS = "https://wms.ign.gob.ar/geoserver/wfs"
TYPE = "ign:lineas_de_aguas_continentales_perenne"
PAGE = 1000
TIMEOUT = httpx.Timeout(90.0)

INSERT = text("""
    INSERT INTO waterways (name, type, geom, source, source_url)
    SELECT feat->'properties'->>'nombre', 'perenne',
           ST_Multi(ST_SetSRID(ST_GeomFromGeoJSON((feat->'geometry')::text), 4326)),
           'IGN', 'https://wms.ign.gob.ar'
    FROM jsonb_array_elements(CAST(:feats AS jsonb)) AS feat
    WHERE feat->'geometry' IS NOT NULL
""")


def main():
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE waterways RESTART IDENTITY"))

    total = 0
    with httpx.Client(timeout=TIMEOUT) as client:
        start = 0
        while True:
            r = client.get(WFS, params={
                "service": "WFS", "version": "2.0.0", "request": "GetFeature",
                "typeNames": TYPE, "outputFormat": "application/json",
                "srsName": "urn:ogc:def:crs:OGC:1.3:CRS84",
                "count": PAGE, "startIndex": start,
            })
            r.raise_for_status()
            feats = r.json().get("features", [])
            if not feats:
                break
            with engine.begin() as conn:
                conn.execute(INSERT, {"feats": json.dumps(feats)})
            total += len(feats)
            print(f"  cargados {total} ríos...", flush=True)
            if len(feats) < PAGE:
                break
            start += PAGE

    with engine.begin() as conn:
        n = conn.execute(text("SELECT count(*) FROM waterways")).scalar()
    print(f"Listo: {n} ríos en PostGIS.")


if __name__ == "__main__":
    main()
