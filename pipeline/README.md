# Pipeline offline — HydroRisk

Procesamiento geoespacial que genera el índice de riesgo por departamento.

## Instalación

```bash
cd pipeline
python -m venv .venv && . .venv/Scripts/activate   # Windows
pip install -r requirements.txt
cp ../.env.example ../.env   # completar DATABASE_URL
```

> GeoPandas/rasterio traen dependencias nativas (GDAL). En Windows conviene
> instalarlas vía conda/mamba si pip falla.

## Datos (los baja `download_stage2.py`)

```
data/
├── departamentos.geojson     # georef / IGN, id = código INDEC
├── waterways.geojson         # IGN, ríos permanentes (WFS)
├── dem_tiles/*.tif           # Copernicus GLO-90 (90 m), ~377 teselas de 1°
├── population.tif            # WorldPop 2020, 1 km, ajustado a ONU
├── static_factors.csv        # salida de static_factors.py
└── flood_events.csv          # opcional, para calibrate.py (se arma a mano)
```

## Orden de ejecución

```bash
# Etapa 2 — una sola vez (o cuando cambian las capas base). No necesita la base.
python download_stage2.py            # ~3 GB
python static_factors.py             # ~1 h (flujo D8, 4 procesos), escribe data/static_factors.csv
python static_factors.py --vectorial # proximidad (POSGAR) y BIO12 sin rehacer el D8
python landcover.py                  # cobertura MapBiomas 1985-2024 (lectura remota)
python static_factors.py --to-db     # igual, y sube department_static_factors

# Diario (lo corre GitHub Actions, ver .github/workflows/daily-index.yml)
python stage1_rainfall.py --weather-only   # lluvia por departamento
python compute_index.py                    # índice con todos los factores

# Pesos del índice (AHP): imprime la matriz, los pesos y la consistencia
python ahp.py

# Calibración (cuando haya data/flood_events.csv)
python calibrate.py

# Exportar la susceptibilidad geográfica al visor (frontend/public/)
python export_frontend.py
python export_rivers.py      # ríos simplificados (rios.geojson, ~4 MB)
python export_provinces.py   # límites provinciales (provincias.geojson)
python export_profiles.py    # perfiles longitudinales de ríos (perfiles.json)
```

`static_factors.py` procesa un departamento por vez: recorta solo las teselas
del DEM que lo tocan, así la memoria depende del departamento más grande y no
del país entero. La Antártida se excluye (`config.SKIP_DEPARTMENTS`).

## Corrida diaria en GitHub Actions

El workflow necesita un solo secreto: `DATABASE_URL` (Settings → Secrets and
variables → Actions). Usar la connection string del pooler de Supabase.
Correr a diario también evita que Supabase pause el proyecto del plan gratis.
