import { useEffect, useState } from "react";
import { colorForLevel, RiskLevel } from "../map/riskColors";
import { ensoTier, ENSO_TIER_COLORS, ENSO_TIER_LABELS } from "../data/ensoSusceptibility";
import { GeoEntry, geoColor, geoLabel } from "../data/geoSusceptibility";

export type SelectedDept = {
  department_id: number;
  name: string;
  province: string;
  total_score: number | null;
  risk_level: RiskLevel | null;
};

type Explanation = {
  scores?: Record<string, number | null>;
  weights?: Record<string, number>;
  missing?: string[];
  confidence?: string;
  note?: string;
};

type Detail = {
  total_score: number | null;
  risk_level: RiskLevel | null;
  calculated_at: string | null;
  model_version: string | null;
  explanation: Explanation | null;
};

type Weather = {
  rain_24h_mm: number | null;
  rain_72h_mm: number | null;
  rain_forecast_mm: number | null;
  observed_at: string | null;
};

const FACTOR_LABELS: Record<string, string> = {
  rain: "Lluvia",
  hand: "HAND",
  waterway: "Proximidad hídrica",
  slope: "Pendiente",
  exposure: "Exposición",
  ponding: "Anegamiento",
  landcover: "Cobertura del suelo",
};

function fmtDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? "—"
    : d.toLocaleString("es-AR", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

const fmtNum = (v: number | null, unit: string, digits = 0) =>
  v == null ? "—" : `${v.toLocaleString("es-AR", { maximumFractionDigits: digits })}${unit}`;

type Props = {
  dept: SelectedDept;
  geo: GeoEntry | null;
  apiUrl: string;
  live: boolean;
  onClose: () => void;
};

export default function DepartmentPanel({ dept, geo, apiUrl, live, onClose }: Props) {
  const [detail, setDetail] = useState<Detail | null>(null);
  const [weather, setWeather] = useState<Weather | null>(null);
  const [loading, setLoading] = useState(false);

  // El detalle (factores, fecha, versión del modelo) sale de la API, no del
  // geojson: el geojson solo trae geometría y el puntaje para el coropleta.
  useEffect(() => {
    setDetail(null);
    setWeather(null);
    if (!live || !apiUrl) return;

    const ctrl = new AbortController();
    setLoading(true);
    const base = `${apiUrl}/api`;
    Promise.allSettled([
      fetch(`${base}/risk/departments/${dept.department_id}`, { signal: ctrl.signal }).then((r) =>
        r.ok ? r.json() : null
      ),
      fetch(`${base}/weather/departments/${dept.department_id}`, { signal: ctrl.signal }).then((r) =>
        r.ok ? r.json() : null
      ),
    ])
      .then(([d, w]) => {
        if (ctrl.signal.aborted) return;
        if (d.status === "fulfilled") setDetail(d.value);
        if (w.status === "fulfilled") setWeather(w.value);
      })
      .finally(() => !ctrl.signal.aborted && setLoading(false));

    return () => ctrl.abort();
  }, [dept.department_id, apiUrl, live]);

  const score = detail?.total_score ?? dept.total_score;
  const level = detail?.risk_level ?? dept.risk_level;
  const tier = ensoTier(dept.department_id);
  const expl = detail?.explanation ?? null;
  const factores = expl?.scores
    ? Object.entries(expl.scores).filter(([, v]) => v != null)
    : [];

  return (
    <div className="panel">
      <button className="close" onClick={onClose} aria-label="Cerrar el detalle del departamento">
        ×
      </button>
      <h2>{dept.name}</h2>
      <div className="prov">{dept.province}</div>

      {score == null ? (
        <>
          <div className="score nodata">s/d</div>
          <div className="level nodata">Sin índice calculado</div>
        </>
      ) : (
        <>
          <div className="score" style={{ color: colorForLevel(level) }}>
            {Math.round(score)}
          </div>
          <div className="level" style={{ color: colorForLevel(level) }}>
            {level ?? "sin nivel"}
          </div>
        </>
      )}

      <div className="enso-chip" style={{ borderLeftColor: ENSO_TIER_COLORS[tier] }}>
        <span className="enso-chip-label">El Niño 2026-27</span>
        {ENSO_TIER_LABELS[tier]}
      </div>

      {geo && (
        <>
          <div className="panel-head">
            Susceptibilidad geográfica:{" "}
            <span style={{ color: geoColor(geo.score) }}>
              {geo.score == null ? "sin dato" : `${Math.round(geo.score)} · ${geoLabel(geo.score)}`}
            </span>
          </div>
          <table className="panel-table">
            <tbody>
              <tr>
                <td>Altura sobre el drenaje (HAND)</td>
                <td className="v">{fmtNum(geo.raw.hand_m, " m", 1)}</td>
              </tr>
              <tr>
                <td>Área en depresiones (anegable)</td>
                <td className="v">{fmtNum(geo.raw.depression_pct, " %", 1)}</td>
              </tr>
              <tr>
                <td>Área a menos de 1 km de un río</td>
                <td className="v">{fmtNum(geo.raw.near_water_pct, " %")}</td>
              </tr>
              <tr>
                <td>Área urbana (2024)</td>
                <td className="v">{fmtNum(geo.raw.urban_pct, " %", 1)}</td>
              </tr>
              <tr>
                <td>Pérdida de monte nativo 1985–2024</td>
                <td className="v">{fmtNum(geo.raw.woody_loss_pp, " pp", 1)}</td>
              </tr>
              <tr>
                <td>Pendiente media</td>
                <td className="v">{fmtNum(geo.raw.slope_deg, "°", 1)}</td>
              </tr>
              <tr>
                <td>Población</td>
                <td className="v">{fmtNum(geo.raw.population, "")}</td>
              </tr>
            </tbody>
          </table>
          {geo.missing.includes("hand") && (
            <div className="panel-missing">
              Sin red de drenaje en el entorno: HAND sin dato.
            </div>
          )}
        </>
      )}

      {loading && <div className="src">Consultando la API…</div>}

      {weather && (
        <table className="panel-table">
          <tbody>
            <tr>
              <td>Lluvia 24 h</td>
              <td className="v">{weather.rain_24h_mm ?? "—"} mm</td>
            </tr>
            <tr>
              <td>Lluvia 72 h</td>
              <td className="v">{weather.rain_72h_mm ?? "—"} mm</td>
            </tr>
            <tr>
              <td>Pronóstico 24 h</td>
              <td className="v">{weather.rain_forecast_mm ?? "—"} mm</td>
            </tr>
          </tbody>
        </table>
      )}

      {factores.length > 0 && (
        <>
          <div className="panel-head">Factores</div>
          <table className="panel-table">
            <tbody>
              {factores.map(([k, v]) => (
                <tr key={k}>
                  <td>{FACTOR_LABELS[k] ?? k}</td>
                  <td className="v">{Math.round(v as number)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}

      {expl?.missing && expl.missing.length > 0 && (
        <div className="panel-missing">
          Sin dato: {expl.missing.map((m) => FACTOR_LABELS[m] ?? m).join(", ")}
          {expl.confidence && <> · confianza {expl.confidence}</>}
        </div>
      )}

      <div className="src">
        {live ? (
          <>
            Calculado: {fmtDate(detail?.calculated_at)}
            <br />
            Modelo {detail?.model_version ?? "—"} · fuente: pipeline HydroRisk
          </>
        ) : (
          "Índice de riesgo sin conectar: se muestra cuando el backend está disponible."
        )}
      </div>
    </div>
  );
}
