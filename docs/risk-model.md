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
| Lluvia acumulada 24 h / 72 h | Dinámico | Open-Meteo + WorldClim | Lluvia interpolada por IDW y relativizada a la media anual (BIO12) |
| Lluvia pronosticada | Dinámico | Open-Meteo | Lluvia esperada próximas horas/días |
| HAND medio | Estático | Copernicus GLO-90 + red IGN | Desnivel sobre el drenaje siguiendo el flujo D8; más bajo = más expuesto |
| Anegamiento | Estático | Copernicus GLO-90 | % del área en depresiones de más de 1 m (agua que se estanca) |
| Densidad de drenaje / % área cerca de agua | Estático | Red hídrica IGN | Cuánta superficie del depto está cerca de cursos de agua |
| Pendiente media | Estático | Copernicus GLO-90 | Terreno más plano acumula/escurre distinto |
| Exposición (población) | Estático | WorldPop 2020 | Suma zonal de población en el departamento |
| Cobertura del suelo | Estático | MapBiomas Argentina col. 2 | % de área urbana (2024) y pérdida de leñosas nativas 1985-2024 |
| API (opcional) | Derivado | Serie de lluvia | Índice de precipitación antecedente, proxy de saturación del suelo |

Los factores **estáticos** se precomputan una vez. Solo la lluvia se actualiza
a diario.

### Hidrología del terreno (HAND y anegamiento)

Por departamento, con un margen de 0,25° alrededor (`pipeline/static_factors.py`,
con pysheds):

1. **Relleno de depresiones** del DEM. La diferencia entre el DEM relleno y
   el original es la profundidad de cada depresión: las de más de 1 m cuentan
   para el factor de anegamiento (por debajo es ruido de un modelo de
   superficie con árboles y edificios).
2. **Dirección de flujo D8**: cada celda drena hacia la vecina de mayor
   pendiente, entre las 8 que la rodean (las zonas planas se resuelven antes).
3. **Acumulación de flujo**: cuántas celdas drenan a través de cada una.
4. **Red de drenaje**: celdas con más de 50 km² de área aportante, más los
   ríos permanentes del IGN (los grandes ríos traen caudal de afuera de la
   ventana y la acumulación local no alcanza a verlos).
5. **HAND**: desnivel entre cada celda y la celda de drenaje a la que llega
   siguiendo el flujo.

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
    lluvia              * 0.299
  + hand                * 0.178
  + anegamiento         * 0.178
  + proximidad_hidrica  * 0.096
  + exposicion          * 0.096
  + cobertura_suelo     * 0.096
  + pendiente           * 0.056
```

### Lluvia: IDW y clima de referencia

- **IDW** (`pipeline/rain_idw.py`): Open-Meteo se consulta en una grilla de
  nodos cada 0,5° (~1.450 nodos). En cada departamento se estima la lluvia en
  puntos cada 0,1° por inverso de la distancia (potencia 2, 8 vecinos) y se
  promedia. Reemplaza el punto único en el centroide.
- **Relativa al clima**: el puntaje de lluvia es el promedio de la lluvia de
  72 h en absoluto (0-120 mm) y de qué porcentaje de la precipitación media
  anual (WorldClim 2.1, BIO12) representa (0-8 %). 60 mm son el 3 % del año en
  Misiones y el 23 % en Mendoza.

### Cobertura del suelo (MapBiomas)

`pipeline/landcover.py` lee los COG anuales de MapBiomas Argentina colección
2 en el nivel de pirámide de ~120 m, por ventana de cada departamento:
- **Área urbana** (clase 24) en 2024: 0 % → 0, ≥ 40 % → 100.
- **Pérdida de leñosas nativas** (bosques 3, 4, 6 y arbustales 66, 77) entre
  1985 y 2024, en puntos porcentuales del área: 0 → 0, ≥ 30 pp → 100.

El factor es el promedio de los dos. Mide cuánto escurre el agua, no dónde se
acumula.

### Pesos por AHP (Proceso Analítico Jerárquico, Saaty)

Los pesos no se eligen a mano: salen de una matriz de comparaciones de a
pares (`pipeline/ahp.py`). Cada par se juzga en la escala de Saaty (1 = igual
de importantes, 3 = moderadamente más, 5 = fuertemente más; 2 y 4 son
intermedios). Los pesos son el autovector principal normalizado y la **razón
de consistencia** (CR) controla que los juicios no se contradigan.

|  | Lluvia | HAND | Proximidad | Pendiente | Exposición | Anegamiento | Cobertura |
|---|---|---|---|---|---|---|---|
| **Lluvia** | 1 | 2 | 3 | 4 | 3 | 2 | 3 |
| **HAND** | 1/2 | 1 | 2 | 3 | 2 | 1 | 2 |
| **Proximidad** | 1/3 | 1/2 | 1 | 2 | 1 | 1/2 | 1 |
| **Pendiente** | 1/4 | 1/3 | 1/2 | 1 | 1/2 | 1/3 | 1/2 |
| **Exposición** | 1/3 | 1/2 | 1 | 2 | 1 | 1/2 | 1 |
| **Anegamiento** | 1/2 | 1 | 2 | 3 | 2 | 1 | 2 |
| **Cobertura** | 1/3 | 1/2 | 1 | 2 | 1 | 1/2 | 1 |

**CR = 0,005** (se acepta por debajo de 0,10).

Criterios de los juicios:
- **Lluvia** domina: es el disparador; sin lluvia (o crecida) no hay evento.
- **HAND y anegamiento** pesan igual: son los dos mecanismos físicos de
  inundación (desborde de ríos y agua estancada en llanura).
- **Proximidad** pesa menos que HAND porque mide en parte lo mismo.
- **Exposición** mide impacto, no amenaza: importa pero no debe dominar.
- **Pendiente** es la más redundante con HAND.
- **Cobertura del suelo** cambia cuánto escurre el agua, no dónde se acumula:
  a la par de la proximidad y la exposición.

Los juicios son una propuesta razonada, **sin calibrar** contra eventos
reales. `calibrate.py` sirve para revisarlos cuando haya datos históricos.
Para cambiarlos se edita `JUDGMENTS` en `ahp.py` y `config.WEIGHTS` se
recalcula solo.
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
