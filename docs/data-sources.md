# Fuentes de datos — HydroRisk Argentina

Checklist de descargas para la Fase 0. Todo lo estático se baja una vez.
El clima es API (no se descarga).

> Verificá las URLs al momento de bajar: los portales oficiales reorganizan
> rutas seguido. Los nombres de organismo/capa son estables aunque cambie el link.

---

## 1. Estáticas (descarga única)

### Departamentos / partidos  ⭐ base de todo
- **Organismo:** IGN — Capas SIG
- **Capa:** Unidades administrativas → **Departamento** (incluye partidos de Bs. As.)
- **Portal:** https://www.ign.gob.ar/NuestrasActividades/InformacionGeoespacial/CapasSIG
- **Alternativa:** datos.gob.ar (dataset IGN de límites administrativos)
- **Formato:** Shapefile o GeoJSON
- **Licencia:** uso libre citando IGN
- **Uso:** unidad de análisis; se le pega el índice. ~530 polígonos.

### Provincias
- **Organismo:** IGN — Capas SIG → Unidades administrativas → Provincia
- **Formato:** Shapefile / GeoJSON
- **Uso:** capa de contexto y agrupación.

### Red hidrográfica (ríos / arroyos)
- **Organismo:** IGN — Capas SIG → Hidrografía → **Curso de agua** (permanente/temporario)
- **Formato:** Shapefile / GeoJSON (líneas)
- **Uso:** proximidad hídrica, densidad de drenaje, y red de drenaje para HAND.

### Cuencas hídricas
- **Organismo:** Subsecretaría de Recursos Hídricos (SSRH) / IGN
- **Respaldo:** **HydroSHEDS** (global, ~500 m — solo si no hay dato nacional; es grueso)
- **Formato:** Shapefile / GeoJSON (polígonos)
- **Uso:** capa de contexto; opcional para perfiles regionales de normalización.

### DEM (modelo digital de elevación)  ⭐ para HAND y pendiente
- **Opción A:** **MDE-Ar (IGN)** — Modelo Digital de Elevaciones de Argentina (~30 m)
- **Opción B:** **SRTM 30 m** — USGS EarthExplorer u OpenTopography
- **Opción C:** **Copernicus GLO-30** — 30 m, buena calidad
- **Formato:** GeoTIFF (raster)
- **Licencia:** SRTM dominio público; Copernicus/IGN uso libre citando
- **Uso:** derivar HAND, pendiente. Se recorta a Argentina.

### Población (exposición)
- **Opción A:** **GHSL — GHS-POP** (JRC, Comisión Europea), 100 m / 1 km
- **Opción B:** **WorldPop** — Argentina, 100 m
- **Formato:** GeoTIFF (raster)
- **Licencia:** GHSL uso libre; WorldPop CC-BY
- **Uso:** suma zonal de población por departamento.

---

## 2. Dinámica (API, no se descarga)

### Clima — Open-Meteo  ⭐ único dato que se actualiza
- **Forecast API:** https://open-meteo.com/en/docs
- **Historical/Archive API:** https://open-meteo.com/en/docs/historical-weather-api
- **Parámetros:** `precipitation` (acumulada 24 h / 72 h) y pronóstico
- **Consulta:** por **centroide de cada departamento** (~530 llamadas diarias)
- **Licencia:** uso libre no comercial, CC-BY; sin API key para volumen bajo
- **Nota:** respetar rate limits; cachear; timeouts + reintentos limitados.

---

## 3. No usar en el MVP (por qué)

| Fuente | Motivo |
|---|---|
| INA / SNIH (nivel de ríos en tiempo real) | API inestable/poco documentada; no viable a escala nacional. Se reserva al piloto. |
| SMN (alertas) | Sin API pública estable de alertas; no se integra automático en el MVP. |

---

## 4. Metadata a registrar por capa

Al cargar cada capa, guardar en `data_sources`:

```
name, url, type, license, refresh_frequency, retrieved_at, quality_notes
```

Y en cada geometría/registro: `source`, `source_url`, `retrieved_at`.

---

## 5. Checklist Fase 0

- [ ] Departamentos IGN (shapefile/GeoJSON)
- [ ] Provincias IGN
- [ ] Red hidrográfica IGN
- [ ] Cuencas (SSRH/IGN) — opcional para v0.1
- [x] DEM: Copernicus GLO-90 (90 m), teselas de AWS Open Data
- [x] Población: WorldPop 2020, 1 km, ajustado a ONU
- [x] Clima de referencia: WorldClim 2.1, BIO12 (precipitación media anual), 2,5'
- [x] Cobertura del suelo: MapBiomas Argentina colección 2 (1985 y 2024), CC BY-SA
- [ ] Probar una llamada a Open-Meteo con un centroide de ejemplo
- [ ] Verificar CRS de cada capa y anotar licencia/fecha

Ver también: [`risk-model.md`](risk-model.md), [`limitations.md`](limitations.md).
