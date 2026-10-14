# LAN — HydroRisk Argentina (v2, escala nacional)

> Reescritura del plan original con foco en cobertura nacional **terminable**.
> Cambio central respecto de la v1: la unidad de análisis nacional es el
> **departamento/partido**, no el punto arbitrario. Todo lo demás se acomoda a eso.

---

## 0. Qué cambia respecto del LAN original

| Tema | v1 | v2 (esta) |
|---|---|---|
| Cobertura | Nacional (vaga) + piloto | Nacional real, por departamento |
| Unidad de análisis | Punto arbitrario | Departamento (~530 polígonos) |
| Cálculo del índice | On-the-fly | Precomputado offline, servido |
| Capas base | GeoJSON en Leaflet | Vector tiles (PMTiles + MapLibre) |
| Factores de riesgo | Elevación + pendiente cruda | HAND + densidad de drenaje + zonal stats |
| Reportes / IA / Telegram | En P1 | Fuera del MVP (post) |
| Piloto alta resolución | Núcleo del MVP | Opcional, después de lo nacional |

El resto del posicionamiento del LAN original se mantiene.

---

## 1. Definición y posicionamiento

**HydroRisk Argentina** es una plataforma geoespacial experimental que integra
datos públicos meteorológicos, hidrológicos y territoriales para mostrar un
**índice orientativo de riesgo hídrico por departamento** en todo el país.

No reemplaza al SMN, INA, IGN ni Defensa Civil. Integra y contextualiza
información pública para facilitar la interpretación territorial. La resolución
nacional es **gruesa (nivel departamento) y orientativa**, y así se comunica.

---

## 2. Arquitectura de dos niveles

**Nivel 1 — Nacional (el MVP):**
Coropleta por departamento. Un índice precomputado por unidad. Cobertura
completa del país. Es la vista principal y lo único que hay que terminar para
tener producto.

**Nivel 2 — Piloto (opcional, después):**
Una cuenca o municipio de Patagonia a alta resolución (grilla fina / por punto /
nivel de río si hay dato). Solo se encara una vez que lo nacional está en pie.

No es "nacional o piloto": es "nacional grueso + piloto fino más adelante".

---

## 3. Unidad de análisis y resolución

- **Unidad nacional:** departamento/partido (capa IGN, ~530 polígonos).
- **Por qué:** número tratable, precomputable, y mapea a jurisdicciones reales
  (municipio / Defensa Civil), que son los usuarios de decisión.
- **Resolución declarada:** nivel departamento, orientativa. No se promete
  riesgo por dirección a escala nacional.

### CRS
- Intercambio / web: **EPSG:4326**.
- Cálculos de área/estadística zonal nacional: proyección **equal-area**
  única para todo el país (Albers Argentina / LAEA), porque las fajas POSGAR
  no cubren el país completo en una sola.
- Distancias locales en el piloto: **POSGAR 2007** en la faja correspondiente
  (EPSG:5343–5349).

---

## 4. Stack técnico

**Frontend**
- React + TypeScript + Vite
- **MapLibre GL** (no Leaflet) para soportar vector tiles
- **PMTiles** para servir las capas base sin servidor de tiles
- Tailwind CSS
- TanStack Query
- Recharts (series temporales de lluvia/índice)
- Zod (validar respuestas del backend)

**Backend**
- **FastAPI** + Python
- Pydantic, SQLAlchemy, GeoAlchemy2
- Sirve: departamentos, índice por departamento, clima por departamento

**Procesamiento offline (el corazón del proyecto)**
- **GeoPandas** + **rasterstats** para estadística zonal
- **Shapely**, **Rasterio**
- Genera de una vez los factores estáticos por departamento y los persiste

**Base de datos**
- **PostgreSQL + PostGIS** (hosting realista: **Supabase**, que trae PostGIS)
- Índices GiST sobre geometrías; índice por fecha en observaciones/forecasts

**Tiles**
- **tippecanoe** para generar vector tiles
- **mapshaper** para simplificar geometrías antes de tilear

**Automatización**
- **GitHub Actions** programado (diario): recalcula solo la parte dinámica
  (clima) y re-combina con los factores estáticos ya precomputados

---

## 5. Fuentes de datos (concretas)

**Geográficas / estáticas**
- Departamentos y provincias: **IGN**
- Red hidrográfica (ríos/arroyos): **IGN**
- Cuencas: **IGN** / recursos hídricos nacionales (HydroSHEDS solo como respaldo,
  es grueso ~500 m)
- DEM: **SRTM 30 m** (cubre todo el país) o **MDE-Ar (IGN)** donde haya más detalle
- Población: raster **GHSL** o **WorldPop** (suma zonal por departamento; no hace
  falta una API de población)

**Meteorológicas / dinámicas**
- **Open-Meteo** (MVP): lluvia acumulada y pronóstico por **centroide de
  departamento** (~530 llamadas diarias, cacheables y batcheables)
- Alternativa/independencia futura: producto grillado de lluvia (GPM/IMERG)

**Hidrológicas en tiempo real (INA / SNIH)**
- **No a escala nacional** — la API es inestable y poco documentada.
- Se reserva para el piloto de alta resolución, si se hace.

**Metadata obligatoria por capa**
`source`, `source_url`, `retrieved_at`, `valid_from`, `valid_until`,
`license`, `data_quality`.

---

## 6. Modelo de datos (recortado al MVP)

```
departments
  id, name, province, code, geom, centroid, source, updated_at

department_static_factors        -- precomputado una vez
  department_id, hand_mean, drainage_density, pct_area_near_water,
  elevation_mean, slope_mean, population_exposed, source, computed_at

weather_by_department            -- dinámico, diario
  id, department_id, observed_at, rain_24h_mm, rain_72h_mm,
  rain_forecast_mm, api_source, raw_payload

risk_assessments                 -- índice combinado, por corrida
  id, department_id, calculated_at, rain_score, waterway_score,
  hand_score, slope_score, exposure_score, total_score, risk_level,
  explanation, model_version

waterways
  id, name, type, geom, source, source_url

data_sources
  id, name, url, type, license, refresh_frequency, last_success_at, quality_notes

ingestion_runs
  id, source, started_at, finished_at, status, records_received,
  records_saved, error_message
```

(Se dejan afuera del MVP: `flood_events`, `infrastructure`, `subscriptions`,
`weather_observations` a escala de punto. Vuelven con el piloto o post-MVP.)

---

## 7. Índice de riesgo

Índice explicable y orientativo, **calculado por departamento**. No es un
pronóstico hidrológico oficial.

### Variables (por departamento)
- Lluvia acumulada 24 h y 72 h + lluvia pronosticada (dinámico)
- **HAND medio** (altura sobre el drenaje más cercano) — reemplaza "elevación
  relativa" cruda
- **Densidad de drenaje** / % de área cerca de cursos de agua
- Pendiente media
- Exposición: población expuesta (raster GHSL/WorldPop)
- (Opcional) API — índice de precipitación antecedente, derivado de la propia
  serie de lluvia, como proxy de saturación del suelo

### Fórmula inicial
```
score =
  lluvia              * 0.35
  hand                * 0.20   (más bajo/plano respecto al drenaje = más riesgo)
  proximidad_hidrica  * 0.20
  pendiente           * 0.10
  exposicion          * 0.15
```
Los pesos son **configurables por región/perfil** y están **sin calibrar**: es
un guess razonable, no un modelo validado. Se declara como limitación.

### Normalización (donde está la dificultad real)
- Cada variable se normaliza a 0–100 **con umbrales explícitos y documentados**.
- La normalización de lluvia es **regional** (50 mm no significan lo mismo en
  Patagonia árida que en el litoral): se define por perfil de departamento/región.
- Si falta una variable clave, mostrar **"datos insuficientes"** o bajar la
  confianza, nunca inventar.

### Clasificación
| Rango | Nivel | Color |
|---|---|---|
| 0–24 | Bajo | verde |
| 25–49 | Moderado | amarillo |
| 50–74 | Alto | naranja |
| 75–100 | Crítico | rojo |

Cada resultado muestra: puntaje, nivel, fecha, versión del modelo, variables
usadas, datos faltantes, fuente de cada variable, y advertencia de uso orientativo.

> Nota reputacional: en el demo público, etiquetar todo como
> **"prototipo / caso de estudio"** de forma visible. No es solo un disclaimer al pie.

---

## 8. Pipeline de datos

**Estático (se corre una vez, se re-corre solo si cambian las capas base):**
1. Cargar departamentos, red hídrica, DEM, raster de población.
2. Calcular HAND desde el DEM + red de drenaje.
3. Estadística zonal por departamento (rasterstats): HAND medio, pendiente
   media, población expuesta, densidad de drenaje, % área cerca de agua.
4. Persistir en `department_static_factors`.

**Dinámico (diario, GitHub Actions):**
1. Open-Meteo por centroide de cada departamento → `weather_by_department`.
2. Normalizar lluvia + combinar con factores estáticos → `risk_assessments`.
3. Registrar la corrida en `ingestion_runs`.

Esto colapsa la mayoría de la "automatización" del LAN original: casi todo el
riesgo es estático; solo el clima se actualiza.

---

## 9. API (recortada)

```
GET /api/departments                      -- geometrías (o vía tiles) + metadata
GET /api/departments/{id}
GET /api/risk/departments                 -- índice de todos (para el coropleta)
GET /api/risk/departments/{id}            -- detalle + explicación
GET /api/risk/departments/{id}/history    -- serie temporal
GET /api/weather/departments/{id}
GET /api/data-sources
GET /api/ingestion-runs
GET /api/health
```

Seguridad: validar ids, rate limiting, no exponer claves, registrar corridas.

---

## 10. Pantallas (recortadas)

**Inicio**
- Nombre, propósito, advertencia (no reemplaza alertas oficiales), botón explorar,
  fuentes, fecha de actualización, etiqueta "prototipo".

**Mapa nacional (vista principal)**
- Coropleta por departamento coloreado por nivel de riesgo
- Capas base (ríos, cuencas, provincias) como vector tiles
- Leyenda, filtro por nivel, búsqueda de departamento/provincia
- Panel de detalle al hacer clic en un departamento

**Detalle de departamento**
- Puntaje y nivel actual
- Factores del resultado (lluvia, HAND, proximidad, pendiente, exposición)
- Lluvia acumulada + pronóstico
- Serie temporal del índice
- Fuentes, fecha, versión del modelo, datos faltantes

**Fuentes y metodología**
- Qué significa el índice, cómo se calcula, limitaciones, fuentes,
  frecuencia de actualización, versión del modelo.

(Fuera del MVP: reportar evento, detalle por punto, infraestructura.)

---

## 11. Roadmap recortado

**Fase 0 — Datos y decisiones**
- Descargar y validar: departamentos IGN, red hídrica IGN, DEM SRTM, raster población.
- Definir CRS, umbrales de normalización iniciales, perfiles regionales.
- Crear repo + README + `/docs` esqueleto.

**Fase 1 — Pipeline offline del índice (núcleo)**
- Calcular HAND + estadística zonal por departamento.
- Normalizar + combinar en índice. Persistir en PostGIS.
- Versionar el modelo. Validar geometrías y rangos.

**Fase 2 — Backend mínimo**
- FastAPI sirviendo departamentos, índice y detalle.
- `/health`, manejo de errores, `data-sources`.

**Fase 3 — Frontend nacional**
- MapLibre + PMTiles: coropleta por departamento + capas base.
- Panel de detalle, leyenda, búsqueda, filtros.

**Fase 4 — Clima dinámico + recálculo**
- Open-Meteo por centroide, cache, timeouts.
- GitHub Actions diario que recombina y persiste. Registro de corridas.

**Fase 5 — Docs + deploy**
- Supabase (PostGIS) + Vercel (front) + Render/Fly (API).
- README completo, diagramas, capturas, `/docs/risk-model.md`,
  `/docs/limitations.md` honestos.

**Post-MVP (no bloquea el portfolio)**
- Piloto de alta resolución (cuenca Patagonia): grilla fina, nivel de río INA.
- Alertas (umbral por departamento).
- Reportes ciudadanos (con moderación).
- Resumen por IA sobre datos estructurados (nunca calcula el puntaje;
  cuidado con inyección de texto en reportes).

---

## 12. Qué queda explícitamente fuera del MVP

- Reportes ciudadanos, alertas Telegram/email, resumen por IA.
- Detalle de riesgo por punto/dirección a escala nacional.
- Nivel de ríos en tiempo real (INA) nacional.
- Docker/Redis/Celery/workers (solo si el proyecto crece).

Motivo: ninguno demuestra el core (GIS + full stack + índice explicable) mejor
que el mapa nacional por departamento, y todos agregan estado, moderación,
costo o superficie de ataque.

---

## 13. Criterios de éxito

**Técnicos**
- Arranca siguiendo el README.
- Respuestas API validadas (Zod / Pydantic).
- Geometrías válidas, consultas espaciales indexadas.
- Todo dato con fuente y timestamp; secretos fuera del repo.
- Corridas con estado de éxito/error.

**Funcionales**
- Ver el mapa de riesgo por departamento de todo el país.
- Abrir un departamento y ver su puntaje explicado.
- Ver lluvia acumulada y pronóstico.
- Ver fecha de actualización y versión del modelo.
- Entender los colores y las limitaciones.

**Portfolio**
- Demo pública, README profesional, diagrama de arquitectura y de datos,
  capturas, decisiones técnicas, limitaciones, roadmap.

---

## 14. Riesgos y mitigaciones (actualizados)

| Riesgo | Mitigación |
|---|---|
| Nacional explota por escala | Unidad = departamento, todo precomputado, vector tiles |
| Normalización de lluvia mal calibrada | Umbrales por región, declarada como limitación |
| INA no da dato nacional | No se usa a nivel nacional; se reserva al piloto |
| PostGIS gestionado gratis escaso | Supabase (trae PostGIS) |
| Índice de juguete confundido con alerta | Etiqueta "prototipo", disclaimers visibles, granularidad gruesa |
| Modelo simplista | Se llama índice orientativo, pesos configurables sin calibrar |
| Capas nacionales lentas | Vector tiles + simplificación (tippecanoe/mapshaper) |
| Claves expuestas | Variables de entorno, secretos fuera del repo |
| Proyecciones incorrectas | Equal-area nacional para áreas; POSGAR faja para distancias locales |

---

## 15. Orden recomendado

1. Elegir y descargar las capas nacionales concretas (IGN, SRTM, población).
2. Validar disponibilidad y calidad de esos datos.
3. Crear repo + docs.
4. Backend + PostGIS (Supabase).
5. Pipeline offline: HAND + zonal stats + índice por departamento.
6. Frontend MapLibre + PMTiles con el coropleta nacional.
7. Clima Open-Meteo por centroide.
8. Recálculo diario automatizado.
9. Docs honestas + deploy.
10. (Después) Piloto de alta resolución, alertas, reportes, IA.

---

**Resultado esperado:** visor nacional de riesgo hídrico por departamento para
todo el país, construido con React/MapLibre, FastAPI y PostGIS, con un índice
explicable precomputado, actualización diaria del clima, y documentación honesta
de fuentes y limitaciones. Terminable, honesto y fuerte como caso de estudio.
