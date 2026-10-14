# Modelo de riesgo — HydroRisk Argentina

> Documento de metodología del índice de riesgo hídrico.
> Versión del modelo: **v0.1** (sin calibrar).

---

## 1. Qué es y qué no es

El índice de HydroRisk es un valor **orientativo y explicable** de 0 a 100 que
combina factores hidrológicos y territoriales por **departamento**. Sirve para
ordenar y comparar unidades territoriales, no para pronosticar una inundación.

**No es:**
- Un pronóstico hidrológico.
- Un sistema de alerta oficial.
- Un modelo hidrodinámico ni un mapa de inundación.
- Un valor calibrado contra eventos reales (todavía).

Cada resultado se muestra siempre con: puntaje, nivel, fecha de cálculo,
versión del modelo, variables usadas, datos faltantes, fuente de cada variable
y una advertencia de uso orientativo.

---

## 2. Unidad de análisis

- **Departamento / partido** (capa IGN, ~530 polígonos).
- Todo se calcula y se guarda por departamento.
- Resolución declarada: gruesa, a nivel jurisdiccional. No se estima riesgo por
  dirección a escala nacional.

---

## 3. Variables

| Variable | Tipo | Fuente | Descripción |
|---|---|---|---|
| Lluvia acumulada 24 h / 72 h | Dinámico | Open-Meteo | Lluvia reciente sobre el centroide del departamento |
| Lluvia pronosticada | Dinámico | Open-Meteo | Lluvia esperada próximas horas/días |
| HAND medio | Estático | DEM SRTM + red drenaje | Altura sobre el drenaje más cercano; más bajo = más expuesto |
| Densidad de drenaje / % área cerca de agua | Estático | Red hídrica IGN | Cuánta superficie del depto está cerca de cursos de agua |
| Pendiente media | Estático | DEM SRTM | Terreno más plano acumula/escurre distinto |
| Exposición (población) | Estático | GHSL / WorldPop | Suma zonal de población en el departamento |
| API (opcional) | Derivado | Serie de lluvia | Índice de precipitación antecedente, proxy de saturación del suelo |

Los factores **estáticos** se precomputan una vez (estadística zonal con
GeoPandas + rasterstats). Solo la lluvia se actualiza a diario.

---

## 4. Normalización

Cada variable se lleva a una escala **0–100** con umbrales explícitos. Acá está
la mayor fuente de incertidumbre del modelo, así que los umbrales se documentan
y se versionan.

- **Lluvia:** normalización **regional**. 50 mm no significan lo mismo en
  Patagonia árida que en el litoral. Se define un perfil de umbrales por región
  climática o por departamento.
- **HAND:** menor HAND → mayor score. Umbral de saturación configurable
  (p. ej. HAND > X m aporta 0).
- **Proximidad hídrica / densidad de drenaje:** más área cerca de cursos →
  mayor score.
- **Pendiente:** perfil por región (pendientes muy bajas pueden significar
  acumulación; muy altas, escurrimiento rápido).
- **Exposición:** normalizada respecto a la distribución nacional de población
  por departamento (percentiles), para que no domine solo el AMBA.

Si falta una variable con peso relevante, el resultado marca
**"datos insuficientes"** o reduce la confianza. Nunca se imputa un valor inventado.

---

## 5. Fórmula

```
score =
    lluvia              * 0.35
  + hand                * 0.20
  + proximidad_hidrica  * 0.20
  + pendiente           * 0.10
  + exposicion          * 0.15
```

- Los pesos suman 1.0 y están **sin calibrar**: son un punto de partida
  razonable, no un modelo validado.
- Los pesos son **configurables por región/perfil**. La idea es que una cuenca
  de montaña y una de llanura no usen la misma combinación.
- La **exposición** modula el riesgo por impacto potencial, no por amenaza. Se
  documenta esta decisión porque mezcla amenaza y exposición en un solo número
  (es una simplificación consciente para el MVP).

### Circularidad a evitar
Si más adelante se agrega un factor "historial de eventos", **no** debe usarse a
la vez como input del score y como verdad de terreno para validar el mismo
score. Una cosa o la otra.

---

## 6. Clasificación

| Rango | Nivel | Color |
|---|---|---|
| 0–24 | Bajo | verde |
| 25–49 | Moderado | amarillo |
| 50–74 | Alto | naranja |
| 75–100 | Crítico | rojo |

Los colores no son el único canal de información: el nivel también se muestra
como texto (accesibilidad / daltonismo).

---

## 7. Versionado

- **`model_version`** se guarda en cada `risk_assessment`.
- Cambia cuando cambian: variables, pesos, umbrales de normalización o la
  clasificación.
- El historial permite comparar cómo se movió el índice por cambios del modelo
  vs. cambios reales de los datos.

**v0.1** — versión inicial descrita en este documento. Pesos y umbrales por
defecto, sin calibración contra eventos.

---

## 8. Roadmap del modelo

1. v0.1 — índice base sin calibrar (este documento).
2. Perfiles de normalización por región climática.
3. Incorporar API (precipitación antecedente) como proxy de saturación.
4. Calibración exploratoria contra eventos históricos documentados
   (sin usar el historial como input del score).
5. Piloto de alta resolución (grilla fina / nivel de río) en una cuenca.

Ver también: [`limitations.md`](limitations.md).
