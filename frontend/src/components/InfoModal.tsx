import { RISK_COLORS, RiskLevel } from "../map/riskColors";
import { ENSO_TIER_COLORS, ENSO_TIER_LABELS, EnsoTier } from "../data/ensoSusceptibility";
import { GEO_CLASSES } from "../data/geoSusceptibility";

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
  ["Elevación (DEM)", "Copernicus GLO-90 (90 m)"],
  ["Población", "WorldPop 2020 (1 km)"],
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
        Si a un departamento le falta una variable, su peso se reparte entre las
        que sí tiene.
      </p>

      <h3>Susceptibilidad geográfica</h3>
      <p>
        Es la parte del índice que <strong>no depende de la lluvia</strong>:
        HAND, proximidad a ríos, pendiente y exposición, con los mismos pesos.
        Muestra qué departamentos son más propensos a inundarse por su terreno,
        sus ríos y su población, antes de que llueva. Está calculada con datos
        reales para 528 departamentos (todos menos la Antártida) y no cambia día
        a día. Al tocar un departamento se ven los valores de cada factor.
      </p>
      <div className="levels">
        {GEO_CLASSES.map((k) => (
          <div className="lrow" key={k.min}>
            <span className="swatch" style={{ background: k.color }} />
            {k.label}
          </div>
        ))}
      </div>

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
            <strong>Datos en vivo:</strong> el índice combina la lluvia del día
            (Open-Meteo) con los factores geográficos. Se recalcula a diario.
          </li>
        )}
        <li>
          <strong>La capa de susceptibilidad geográfica usa datos reales</strong>{" "}
          aunque el índice esté en modo de ejemplo.
        </li>
        <li>
          <strong>HAND aproximado:</strong> se mide como la altura sobre el río
          permanente más cercano en línea recta, no siguiendo el recorrido del
          agua.
        </li>
        <li>
          <strong>Anegamiento en llanura:</strong> 13 departamentos de la pampa
          (Pehuajó, General Villegas, Pinamar y otros) no tienen ríos
          permanentes cerca y quedan sin HAND. Ahí la inundación suele ser por
          agua estancada en terreno plano, que este índice subestima.
        </li>
        <li>Resolución a nivel departamento: orientativa, no por dirección.</li>
        <li>Índice sin calibrar contra eventos históricos.</li>
        <li>Nivel de ríos en tiempo real (INA) no se usa a escala nacional.</li>
      </ul>

      <div className="modelinfo">
        Modelo v0.1 · {mode === "sample" ? "Índice de ejemplo" : "Índice en vivo"} · Factores geográficos: Copernicus, IGN, WorldPop · 529 departamentos
      </div>
    </aside>
  );
}
