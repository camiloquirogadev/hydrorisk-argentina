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
- **DEM (SRTM 30 m):** resolución limitada; el HAND derivado hereda ese límite.
- **Población (GHSL / WorldPop):** estimaciones de raster, no censo oficial fino.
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
