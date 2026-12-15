# HydroRisk Argentina

Visor nacional de riesgo hídrico por departamento. Integra datos públicos de
terreno, hidrografía, cobertura del suelo, población y lluvia en un índice
orientativo y explicable, calculado para los 529 departamentos continentales
e insulares del país.

> Proyecto personal y académico (TUSIGyT). **No es un sitio oficial** ni está
> afiliado al IGN, SMN, INA ni a ningún organismo público, y **no reemplaza**
> sus alertas. Uso no comercial. Ver [`docs/limitations.md`](docs/limitations.md).

![Visor de HydroRisk: Argentina por departamento con la capa de susceptibilidad El Niño 2026-27, panel de capas, escala y rótulo con fuentes y SRC](docs/img/visor.png)

_El visor corriendo en local. El índice en vivo necesita el backend conectado; sin él se
muestran las capas que no dependen de la lluvia._

## Qué calcula

El índice (0 a 100) es una suma ponderada de siete factores normalizados:

| Factor | Peso | Cómo se obtiene |
|---|---|---|
| Lluvia de 72 h | 30 % | Open-Meteo interpolado por IDW; mitad absoluta, mitad relativa a la media anual (WorldClim BIO12) |
| HAND | 18 % | Altura sobre el drenaje siguiendo la dirección de flujo D8 (Copernicus DEM 90 m) |
| Anegamiento | 18 % | % del área en depresiones de más de 1 m |
| Proximidad a ríos | 10 % | % del área a menos de 1 km de un río (buffer en POSGAR 2007 por faja) |
| Exposición | 10 % | Población (WorldPop), por percentil |
| Cobertura del suelo | 10 % | Área urbana y pérdida de monte nativo 1985-2024 (MapBiomas) |
| Pendiente | 6 % | Pendiente media del DEM |

Los pesos salen de un Proceso Analítico Jerárquico (AHP) con razón de
consistencia 0,005. Todavía no están calibrados contra inundaciones
históricas. Detalle en [`docs/risk-model.md`](docs/risk-model.md).

Solo la lluvia cambia a diario; el resto se precalcula una vez. La parte que no
depende de la lluvia se publica como capa propia (susceptibilidad geográfica),
que el visor muestra aunque el backend no esté disponible.

## Estructura

```
pipeline/   procesamiento offline: descarga, hidrología D8, factores, IDW, índice
backend/    API REST (FastAPI) que sirve índice, clima y metadatos
frontend/   visor (React + MapLibre)
sql/        esquema PostGIS y migraciones
docs/       modelo de riesgo, fuentes, limitaciones, capa El Niño
tests/      tests de normalización y AHP
LAN.md      plan de acción del proyecto
```

Base de datos: PostgreSQL + PostGIS en Supabase.

## Visor

Capas: riesgo hídrico (índice en vivo), susceptibilidad geográfica,
susceptibilidad El Niño 2026-27 (contexto cualitativo, no entra en el índice),
cursos de agua con perfil longitudinal al tocar un río principal, población en
símbolos proporcionales, y límites departamentales y provinciales. Incluye
escala gráfica, mapa de ubicación y rótulo con autor, fuentes y SRC.

## Puesta en marcha

1. Crear el proyecto en Supabase y habilitar PostGIS.
2. Copiar `.env.example` a `.env` y completar `DATABASE_URL`.
3. Aplicar `sql/schema.sql`. En una base existente, aplicar las migraciones
   `sql/migrations_*.sql` en orden.
4. Pipeline: ver [`pipeline/README.md`](pipeline/README.md) (descarga ~2 GB y
   cálculo de factores, ~1 h la primera vez).
5. API: `cd backend && uvicorn app.main:app --reload`.
6. Visor: `cd frontend && npm install && npm run dev` (configurar
   `VITE_API_URL` en `frontend/.env`).

La corrida diaria (lluvia + índice) está en
`.github/workflows/daily-index.yml` y necesita el secreto `DATABASE_URL`.

## Tests

```bash
pip install -r requirements-dev.txt
pytest tests -q
```

Cubren las dos partes del índice que son matemática pura y no dependen de los
datos: la normalización de cada factor a 0-100 (con el invertido de HAND, el
recorte de los valores fuera de rango y el caso "sin dato", que no es cero) y el
AHP: que la matriz sea recíproca, que la razón de consistencia quede por debajo
de 0,10 y que los pesos sigan siendo los que publica la tabla de arriba. Solo
necesitan numpy, no hace falta instalar GDAL ni bajar los 2 GB de datos.

## Seguridad

Supabase expone el esquema `public` por su API REST con una clave pública. Este
proyecto no usa esa API: las tablas tienen RLS activado y sin permisos para
`anon` y `authenticated` (`sql/migrations_003_seguridad.sql`). El backend y el
pipeline se conectan directo a Postgres. `.env` no se versiona.

## Fuentes y licencias

- **IGN** (límites, red hídrica, mapa base Argenmap) y **georef / datos.gob.ar** (CC BY 4.0).
- **Copernicus DEM GLO-90**: © DLR e.V. 2010-2014 and © Airbus Defence and Space
  GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all
  rights reserved.
- **WorldPop** 2020, 1 km (CC BY 4.0).
- **WorldClim 2.1** (Fick y Hijmans, 2017): uso académico o no comercial; los
  datos originales no se redistribuyen.
- **MapBiomas Argentina**, colección 2 (CC BY-SA 4.0).
- **Open-Meteo** (CC BY 4.0; la API gratuita es solo para uso no comercial).

Los datos crudos no están en el repositorio (`data/` no se versiona); lo
publicado son valores derivados por departamento.

## Licencia

El código es MIT: ver [LICENSE](LICENSE). Los datos derivados que se publican mantienen
las condiciones de sus fuentes (ver arriba), varias de ellas de uso no comercial, así que
la licencia del código no las habilita para uso comercial.

## Documentación

- [`docs/risk-model.md`](docs/risk-model.md): metodología, AHP, hidrología
- [`docs/limitations.md`](docs/limitations.md): limitaciones
- [`docs/data-sources.md`](docs/data-sources.md): fuentes y descargas
- [`docs/enso-2026.md`](docs/enso-2026.md): capa El Niño 2026-27
- [`LAN.md`](LAN.md): plan de acción

## Pendiente

Calibrar los pesos contra inundaciones históricas, publicar el sitio y retirar
la capa de El Niño cuando termine el evento (mediados de 2027).
