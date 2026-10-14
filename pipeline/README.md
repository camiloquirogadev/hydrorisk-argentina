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

## Datos esperados (bajar según docs/data-sources.md)

```
data/
├── departamentos.geojson     # IGN
├── waterways.geojson         # IGN red hidrográfica
├── dem.tif                   # SRTM/MDE-Ar/Copernicus 30m, recortado a AR
└── population.tif            # GHS-POP / WorldPop, recortado a AR
```

## Orden de ejecución

```bash
# 1. Cargar departamentos y red hídrica en PostGIS
python load_departments.py

# 2. Calcular raster HAND desde el DEM + drenaje (una vez)
python hand.py

# 3. Estadística zonal por departamento -> department_static_factors
python static_factors.py

# 4. Clima por centroide (dinámico, se repite a diario)
python weather.py

# 5. Combinar en el índice -> risk_assessments
python compute_index.py
```

Los pasos 1-3 se corren una sola vez (o cuando cambian las capas base).
Los pasos 4-5 se automatizan a diario (GitHub Actions).
