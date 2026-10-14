import { RISK_COLORS, RiskLevel } from "../map/riskColors";
import { ENSO_TIER_COLORS, ENSO_TIER_LABELS, EnsoTier } from "../data/ensoSusceptibility";
import { GEO_CLASSES } from "../data/geoSusceptibility";

type Props = { open: boolean; onClose: () => void; mode: "sample" | "live" };

const ENSO_ORDER: EnsoTier[] = ["muy_alta", "alta", "moderada", "baja"];

// Pesos por AHP (pipeline/ahp.py). Si cambian los juicios, actualizar acá.
const WEIGHTS: [string, string][] = [
  ["Lluvia de 72 h, absoluta y relativa al clima del lugar", "30%"],
  ["HAND — altura sobre el drenaje, siguiendo el flujo", "18%"],
  ["Anegamiento — área en depresiones del terreno", "18%"],
  ["Proximidad a cursos de agua", "10%"],
  ["Exposición (población)", "10%"],
  ["Cobertura del suelo — área urbana y pérdida de monte", "10%"],
  ["Pendiente del terreno", "6%"],
];

const SOURCES: [string, string][] = [
  ["Límites y departamentos", "IGN / georef (datos.gob.ar)"],
  ["Basemap", "IGN Argenmap"],
  ["Lluvia y pronóstico", "Open-Meteo"],
  ["Red hídrica", "IGN"],
  ["Elevación (DEM)", "Copernicus GLO-90 (90 m)"],
  ["Población", "WorldPop 2020 (1 km)"],
  ["Clima de referencia", "WorldClim 2.1, BIO12"],
  ["Cobertura del suelo", "MapBiomas Argentina, colección 2"],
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
        <strong>Proyecto personal y académico.</strong> No es un sitio oficial
        ni está afiliado al IGN, SMN, INA ni a ningún organismo público. No
        reemplaza sus alertas: ante riesgo real, la referencia son los
        organismos oficiales y Defensa Civil. La información se ofrece sin
        garantía de exactitud y el autor no se responsabiliza por decisiones
        tomadas a partir de ella.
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
        departamento, con los mismos pesos para todo el país. Los pesos salen
        de un <strong>Proceso Analítico Jerárquico (AHP)</strong>: cada par de
        factores se compara en la escala de Saaty y los pesos son el
        autovector principal de esa matriz. La razón de consistencia da{" "}
        <strong>0,005</strong> (se acepta por debajo de 0,10). Los juicios son
        una propuesta razonada, todavía <em>sin calibrar</em> contra eventos
        reales (v0.1).
      </p>
      <table className="info-table">
        <tbody>
          {WEIGHTS.map(([k, v]) => (
            <tr key={k}><td>{k}</td><td className="w">{v}</td></tr>
          ))}
        </tbody>
      </table>
      <p style={{ fontSize: 11.5, color: "#8a7a52", margin: "8px 0 0", fontStyle: "italic" }}>
        La lluvia se interpola por IDW desde una grilla de Open-Meteo y se
        compara con la precipitación media anual (WorldClim): 60 mm pesan más
        en Mendoza que en Misiones. Si a un departamento le falta una variable,
        su peso se reparte entre las que sí tiene.
      </p>

      <h3>Susceptibilidad geográfica</h3>
      <p>
        Es la parte del índice que <strong>no depende de la lluvia</strong>:
        HAND, anegamiento, proximidad a ríos, pendiente, exposición y cobertura
        del suelo, con los mismos pesos. HAND y anegamiento salen de un análisis hidrológico del
        terreno: relleno de depresiones, dirección de flujo D8, acumulación de
        flujo y red de drenaje.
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
            <strong>Índice sin conectar:</strong> el backend no está
            disponible, así que la capa de riesgo hídrico se muestra sin datos.
            No se muestran puntajes de relleno.
          </li>
        ) : (
          <li>
            <strong>Datos en vivo:</strong> el índice combina la lluvia del día
            (Open-Meteo) con los factores geográficos. Se recalcula a diario.
          </li>
        )}
        <li>
          <strong>La capa de susceptibilidad geográfica usa datos reales</strong>{" "}
          aunque el índice de riesgo no esté conectado.
        </li>
        <li>
          <strong>Modelo de superficie:</strong> el DEM (Copernicus, 90 m)
          incluye árboles y edificios, que generan depresiones falsas; por eso
          solo cuentan las de más de 1 m.
        </li>
        <li>
          <strong>Cuencas cerradas áridas:</strong> en la meseta patagónica hay
          bajos y lagunas sin salida que el factor de anegamiento marca, aunque
          llueva poco. El factor lluvia compensa en el índice completo, no en
          la capa geográfica.
        </li>
        <li>Resolución a nivel departamento: orientativa, no por dirección.</li>
        <li>Índice sin calibrar contra eventos históricos.</li>
        <li>Nivel de ríos en tiempo real (INA) no se usa a escala nacional.</li>
      </ul>

      <div className="modelinfo">
        Modelo v0.1 · {mode === "sample" ? "Índice sin conectar" : "Índice en vivo"} · Factores geográficos: Copernicus, IGN, WorldPop · 529 departamentos
      </div>
    </aside>
  );
}
