# HydroRisk Argentina

Visor nacional de riesgo hídrico por departamento. Integra datos públicos
(hidrografía, elevación, población y clima) en un índice orientativo y explicable,
calculado por departamento para todo el país.

> Prototipo / caso de estudio. **No reemplaza** a SMN, INA ni Defensa Civil.
> Ver [`docs/limitations.md`](docs/limitations.md).

## Arquitectura

Dos niveles:
- **Nacional (MVP):** coropleta por departamento (~530), índice precomputado offline.
- **Piloto (post):** una cuenca a alta resolución.

```
pipeline/   procesamiento offline (GeoPandas + rasterstats): HAND, zonal stats, índice
backend/    API REST (FastAPI) que sirve departamentos, índice y clima
frontend/   visor cartográfico (React + MapLibre + PMTiles)   [pendiente]
sql/        esquema de la base (PostGIS)
docs/       LAN, modelo de riesgo, fuentes y limitaciones
```

Base de datos: **PostgreSQL + PostGIS** (Supabase en desarrollo).

## Puesta en marcha (resumen)

1. Crear proyecto en Supabase y habilitar PostGIS.
2. Copiar `.env.example` a `.env` y completar `DATABASE_URL`.
3. Aplicar el esquema: `sql/schema.sql`.
4. Bajar las capas de [`docs/data-sources.md`](docs/data-sources.md) a `data/`.
5. Correr el pipeline (ver [`pipeline/README.md`](pipeline/README.md)).
6. Levantar la API: `cd backend && uvicorn app.main:app --reload`.

## Documentación

- [`docs/LAN.md`](docs/LAN.md) — plan de acción
- [`docs/risk-model.md`](docs/risk-model.md) — metodología del índice
- [`docs/limitations.md`](docs/limitations.md) — limitaciones
- [`docs/data-sources.md`](docs/data-sources.md) — fuentes y descargas
- [`docs/enso-2026.md`](docs/enso-2026.md) — capa de susceptibilidad El Niño 2026-27

## Estado

En construcción.

- **Visor:** funciona. MapLibre sobre Argenmap del IGN, los 529 departamentos,
  coropleta del índice, capa de susceptibilidad El Niño, panel de detalle por
  departamento y menú de capas. `cd frontend && npm run dev`.
- **Backend:** FastAPI sirviendo índice, clima y metadatos.
- **Pipeline:** Etapa 1 (índice solo-lluvia vía Open-Meteo, sin descargas)
  lista. Etapa 2 (HAND, pendiente, población) pendiente: necesita el DEM y el
  raster de población de [`docs/data-sources.md`](docs/data-sources.md).
- **Datos:** sin base cargada, el visor cae en los puntajes de ejemplo que trae
  el geojson y lo dice en el encabezado.

Pendiente: desplegar, automatizar la corrida diaria y calibrar los umbrales de
normalización por región.
