import { RISK_COLORS, RiskLevel } from "../map/riskColors";
import { ENSO_TIER_COLORS, ENSO_TIER_LABELS, EnsoTier } from "../data/ensoSusceptibility";

type Props = { open: boolean; onClose: () => void; mode: "sample" | "live" };

const ENSO_ORDER: EnsoTier[] = ["muy_alta", "alta", "moderada", "baja"];

const WEIGHTS: [string, string][] = [
  ["Lluvia acumulada (24h / 72h) y pronóstico", "35%"],
  ["HAND — altura sobre el drenaje más cercano", "20%"],
  ["Proximidad a cursos de agua", "20%"],
  ["Pendiente del terreno", "10%"],
  ["Exposición (población)", "15%"],
];

const SOURCES: [string, string][] = [
  ["Límites y departamentos", "IGN / georef (datos.gob.ar)"],
  ["Basemap", "IGN Argenmap"],
  ["Lluvia y pronóstico", "Open-Meteo"],
  ["Red hídrica", "IGN"],
  ["Elevación (DEM) — Etapa 2", "SRTM / MDE-Ar 30 m (a definir)"],
  ["Población — Etapa 2", "GHSL / WorldPop (a definir)"],
];

const LEVELS: [RiskLevel, string][] = [
  ["bajo", "Bajo (0–24)"],
  ["moderado", "Moderado (25–49)"],
  ["alto", "Alto (50–74)"],
  ["critico", "Crítico (75–100)"],
];

export default function InfoModal({ open, onClose, mode }: Props) {
  if (!open) return null;
  return (
    <aside className="info-col">
      <button className="info-close" onClick={onClose} aria-label="Cerrar la información">×</button>
      <h2>Riesgo Hídrico Argentina</h2>
      <p className="lead">
        Plataforma geoespacial experimental que integra datos públicos
        (hidrográficos, de elevación, población y clima) en un índice
        orientativo de riesgo hídrico por departamento, para todo el país.
      </p>

      <div className="warn">
        <strong>Prototipo / caso de estudio.</strong> No reemplaza al SMN, INA
        ni Defensa Civil. Ante riesgo real, la referencia son los organismos
        oficiales.
      </div>

      <h3>El Niño 2026-27</h3>
      <div className="enso-box">
        Está en curso un evento de <strong>El Niño muy fuerte</strong>, con pico
        pronosticado entre <strong>octubre de 2026 y enero de 2027</strong>. En
        primavera-verano la teleconexión deja lluvia muy por encima de lo normal
        en el Litoral y la región pampeana; en Patagonia y Cuyo la señal es la
        contraria. Sobre los ríos Paraná, Paraguay y Uruguay se suma la crecida
        de aguas arriba, que es el mecanismo que suele forzar evacuaciones en
        el corredor fluvial.
      </div>
      <p>
        La capa <em>Susceptibilidad El Niño</em> marca ese contexto por
        departamento con dos criterios explícitos: la señal regional del
        fenómeno (por provincia) y el frente sobre el corredor fluvial. Es{" "}
        <strong>cualitativa y estática</strong>: no sale de un modelo climático,
        no se actualiza sola y <strong>no entra en el índice</strong>. Sirve
        para leer dónde un mismo milímetro de lluvia pesa más esta temporada.
      </p>
      <div className="levels enso-legend">
        {ENSO_ORDER.map((t) => (
          <div className="lrow" key={t}>
            <span className="swatch" style={{ background: ENSO_TIER_COLORS[t] }} />
            {ENSO_TIER_LABELS[t]}
          </div>
        ))}
      </div>

      <h3>Cómo se calcula el índice</h3>
      <p>
        Suma ponderada de variables normalizadas a 0–100, calculada por
        departamento, con los mismos pesos para todo el país. Los pesos están
        <em> sin calibrar</em> (v0.1).
      </p>
      <table className="info-table">
        <tbody>
          {WEIGHTS.map(([k, v]) => (
            <tr key={k}><td>{k}</td><td className="w">{v}</td></tr>
          ))}
        </tbody>
      </table>
      <p style={{ fontSize: 11.5, color: "#8a7a52", margin: "8px 0 0", fontStyle: "italic" }}>
        Pesos objetivo. Si falta una variable, su peso se reparte entre las
        disponibles: en la Etapa 1 la lluvia es la única, así que pesa el 100%.
      </p>

      <h3>Niveles de riesgo</h3>
      <div className="levels">
        {LEVELS.map(([lvl, label]) => (
          <div className="lrow" key={lvl}>
            <span className="swatch" style={{ background: RISK_COLORS[lvl] }} />
            {label}
          </div>
        ))}
      </div>

      <h3>Fuentes de datos</h3>
      <table className="info-table">
        <tbody>
          {SOURCES.map(([k, v]) => (
            <tr key={k}><td>{k}</td><td>{v}</td></tr>
          ))}
        </tbody>
      </table>

      <h3>Estado actual y limitaciones</h3>
      <ul className="lims">
        {mode === "sample" ? (
          <li>
            <strong>Datos de ejemplo:</strong> el backend no está disponible y
            los puntajes del mapa son de relleno, para mostrar la interfaz. No
            salen del modelo ni describen el riesgo real.
          </li>
        ) : (
          <li>
            <strong>Etapa 1:</strong> el índice usa <strong>solo lluvia real</strong>{" "}
            (Open-Meteo). Los factores estáticos —HAND, pendiente, proximidad a
            cursos de agua y exposición— están pendientes (Etapa 2), por eso la
            confianza es <strong>baja</strong> y todavía no refleja la
            vulnerabilidad geográfica.
          </li>
        )}
        <li>Resolución a nivel departamento: orientativa, no por dirección.</li>
        <li>Índice sin calibrar contra eventos históricos.</li>
        <li>Nivel de ríos en tiempo real (INA) no se usa a escala nacional.</li>
      </ul>

      <div className="modelinfo">
        Modelo v0.1 · {mode === "sample" ? "Datos de ejemplo" : "Etapa 1 (solo lluvia)"} · Geometría IGN · 529 departamentos
      </div>
    </aside>
  );
}
