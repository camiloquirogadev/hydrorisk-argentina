# Limitaciones — HydroRisk Argentina

Este proyecto es un **prototipo / caso de estudio** técnico. Estas son sus
limitaciones, dichas de frente.

---

## 1. No reemplaza sistemas oficiales

HydroRisk **no** es un sistema de alerta. Ante riesgo real, la referencia son
**SMN, INA, Defensa Civil** y las autoridades locales. Si el índice contradice
una alerta oficial, la alerta oficial manda.

---

## 2. Resolución gruesa

- La unidad de análisis nacional es el **departamento** (~530 polígonos).
- No se estima riesgo por dirección, barrio ni punto a escala nacional.
- Un departamento grande puede tener zonas muy distintas dentro; el índice es un
  promedio y no lo captura.

---

## 3. El índice está sin calibrar

- Los **pesos** de la fórmula y los **umbrales de normalización** son un punto de
  partida razonable, no un modelo validado contra eventos reales.
- Es orientativo: sirve para comparar y ordenar departamentos, no para afirmar
  una probabilidad de inundación.
- La normalización de la lluvia es especialmente sensible y regional.

---

## 4. Modelo simplificado

- Es una **suma lineal ponderada** de factores normalizados. No hay modelo
  hidrodinámico ni simulación de escurrimiento.
- Mezcla **amenaza** (lluvia, HAND, drenaje) con **exposición** (población) en un
  solo número. Es una simplificación consciente del MVP.
- No incorpora infraestructura hidráulica (defensas, canales, bombeo), uso del
  suelo detallado, ni obras que modifican el comportamiento real.

---

## 5. Limitaciones de datos

- **Lluvia (Open-Meteo):** se consulta por centroide de departamento. Un solo
  punto no representa la variabilidad interna de deptos grandes.
- **DEM (Copernicus GLO-90, 90 m):** es un modelo de superficie (incluye
  edificios y vegetación) y su resolución alcanza para promedios por
  departamento, no para manzanas.
- **HAND aproximado:** se calcula como elevación menos la del río permanente
  más cercano en línea recta, no siguiendo el flujo del agua. En zonas sin
  ríos permanentes cerca (estepa, puna) da valores altos y el factor queda en 0.
- **Anegamiento en llanura no captado:** 13 departamentos de la pampa
  deprimida y el oeste bonaerense / este pampeano (Pehuajó, General Villegas,
  Pinamar, Realicó, Trenel, entre otros) no tienen ríos permanentes a menos
  de ~25 km y quedan **sin HAND**. Justamente ahí la inundación típica es por
  anegamiento (agua que se acumula en un terreno casi plano y sin desagüe),
  no por desborde de ríos. El índice los subestima; mejorarlo requiere un
  factor de acumulación de flujo o de depresiones del terreno.
- **Límites departamentales simplificados** (georef): suficientes para
  promedios, no para bordes finos.
- **Población (WorldPop 2020, 1 km):** estimación modelada, no censo oficial fino.
- **Nivel de ríos en tiempo real (INA / SNIH):** **no se usa a escala nacional**;
  la API es inestable y poco documentada. Se reserva para un piloto futuro.
- **Alertas oficiales:** el SMN no expone una API pública estable de alertas, por
  lo que no se integran automáticamente en el MVP.

---

## 6. Disponibilidad y frescura

- Si una fuente falla, se muestra el último dato disponible con su **fecha**, y
  se marca que no está actualizado (no se oculta el problema).
- El recálculo del clima es **diario**; entre corridas los valores no cambian.
- Los factores estáticos se recomputan solo cuando cambian las capas base.

---

## 7. Alcance del prototipo

- Sin reportes ciudadanos, sin alertas por Telegram/email, sin resumen por IA en
  esta etapa (ver roadmap del LAN).
- Pensado como pieza de portfolio y prueba de concepto, no para operar
  emergencias reales.

---

## 8. Cómo se comunica todo esto en la app

- Etiqueta visible de **"prototipo / caso de estudio"**.
- Cada resultado muestra fuente, fecha, versión del modelo y datos faltantes.
- Sección de metodología accesible desde la interfaz.
- Advertencia de uso orientativo junto al índice.

Ver también: [`risk-model.md`](risk-model.md).
