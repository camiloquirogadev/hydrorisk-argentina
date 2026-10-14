import { useState } from "react";
import { NO_DATA_COLOR, RISK_COLORS, RiskLevel } from "../map/riskColors";
import { ENSO_TIER_COLORS, ENSO_TIER_LABELS, EnsoTier } from "../data/ensoSusceptibility";
import { GEO_CLASSES, GEO_NO_DATA, popRadius } from "../data/geoSusceptibility";

const POP_REFS = [1_000_000, 100_000, 10_000];

const LEVEL_LABELS: Record<RiskLevel, string> = {
  bajo: "Bajo (0–24)",
  moderado: "Moderado (25–49)",
  alto: "Alto (50–74)",
  critico: "Crítico (75–100)",
};

const ENSO_ORDER: EnsoTier[] = ["muy_alta", "alta", "moderada", "baja"];

type Props = {
  showRisk: boolean;
  setShowRisk: (v: boolean) => void;
  showEnso: boolean;
  setShowEnso: (v: boolean) => void;
  showGeo: boolean;
  setShowGeo: (v: boolean) => void;
  showRivers: boolean;
  setShowRivers: (v: boolean) => void;
  showPop: boolean;
  setShowPop: (v: boolean) => void;
  zoom: number;
  showBorders: boolean;
  setShowBorders: (v: boolean) => void;
  showProvinces: boolean;
  setShowProvinces: (v: boolean) => void;
  opacity: number;
  setOpacity: (v: number) => void;
  hasNoData: boolean;
};

export default function LayersMenu(p: Props) {
  const [open, setOpen] = useState(true);

  return (
    <div className="layers">
      <button
        className="layers-head"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        aria-controls="layers-body"
      >
        <h2>Capas</h2>
        <span className="chev" aria-hidden="true">{open ? "▾" : "▸"}</span>
      </button>

      {open && (
        <div className="layers-body" id="layers-body">
          <label className="item">
            <input
              type="checkbox"
              checked={p.showRisk}
              onChange={(e) => p.setShowRisk(e.target.checked)}
            />
            Riesgo hídrico (coropleta)
          </label>

          {p.showRisk && (
            <>
              <div className="slider">
                <label htmlFor="opacity-range">Opacidad</label>
                <input
                  id="opacity-range"
                  type="range"
                  min={0.1}
                  max={1}
                  step={0.05}
                  value={p.opacity}
                  onChange={(e) => p.setOpacity(Number(e.target.value))}
                />
              </div>
              <div className="legend-rows">
                {(Object.keys(RISK_COLORS) as RiskLevel[]).map((lvl) => (
                  <div className="lrow" key={lvl}>
                    <span className="swatch" style={{ background: RISK_COLORS[lvl] }} />
                    {LEVEL_LABELS[lvl]}
                  </div>
                ))}
                {p.hasNoData && (
                  <div className="lrow">
                    <span className="swatch" style={{ background: NO_DATA_COLOR }} />
                    Sin dato
                  </div>
                )}
              </div>
            </>
          )}

          <label className="item">
            <input
              type="checkbox"
              checked={p.showGeo}
              onChange={(e) => p.setShowGeo(e.target.checked)}
            />
            Susceptibilidad geográfica
          </label>

          {p.showGeo && (
            <>
              <div className="legend-rows">
                {GEO_CLASSES.map((k) => (
                  <div className="lrow" key={k.min}>
                    <span className="swatch" style={{ background: k.color }} />
                    {k.label}
                  </div>
                ))}
                <div className="lrow">
                  <span className="swatch" style={{ background: GEO_NO_DATA }} />
                  Sin dato
                </div>
              </div>
              <p className="layer-note">
                Terreno, ríos y población, sin la lluvia del día. Datos reales
                (Copernicus, IGN, WorldPop).
                {p.showRisk && " Apagá la coropleta para verla."}
              </p>
            </>
          )}

          <label className="item">
            <input
              type="checkbox"
              checked={p.showEnso}
              onChange={(e) => p.setShowEnso(e.target.checked)}
            />
            Susceptibilidad El Niño 2026-27
          </label>

          {p.showEnso && (
            <>
              <div className="legend-rows">
                {ENSO_ORDER.map((t) => (
                  <div className="lrow" key={t}>
                    <span className="swatch" style={{ background: ENSO_TIER_COLORS[t] }} />
                    {ENSO_TIER_LABELS[t]}
                  </div>
                ))}
              </div>
              <p className="layer-note">
                Capa de contexto climático, cualitativa. No entra en el índice.
                {(p.showRisk || p.showGeo) && " Apagá las capas de arriba para verla."}
              </p>
            </>
          )}

          <label className="item">
            <input
              type="checkbox"
              checked={p.showBorders}
              onChange={(e) => p.setShowBorders(e.target.checked)}
            />
            Límites departamentales
          </label>

          <label className="item">
            <input
              type="checkbox"
              checked={p.showProvinces}
              onChange={(e) => p.setShowProvinces(e.target.checked)}
            />
            Límites provinciales
          </label>

          <label className="item">
            <input
              type="checkbox"
              checked={p.showRivers}
              onChange={(e) => p.setShowRivers(e.target.checked)}
            />
            Cursos de agua
          </label>

          {p.showRivers && (
            <p className="layer-note">
              Ríos permanentes del IGN. A escala país, solo los principales;
              acercate para ver el resto.
            </p>
          )}

          <label className="item">
            <input
              type="checkbox"
              checked={p.showPop}
              onChange={(e) => p.setShowPop(e.target.checked)}
            />
            Población (símbolos proporcionales)
          </label>

          {p.showPop && (
            <>
              <div className="pop-legend">
                {POP_REFS.map((v) => {
                  const r = Math.max(1.5, popRadius(v, p.zoom));
                  return (
                    <div className="lrow" key={v}>
                      <svg width={46} height={Math.max(12, 2 * r + 2)} className="pop-swatch">
                        <circle cx={23} cy={Math.max(6, r + 1)} r={r} />
                      </svg>
                      {v.toLocaleString("es-AR")} hab.
                    </div>
                  );
                })}
              </div>
              <p className="layer-note">
                Área del círculo proporcional a la población (WorldPop 2020).
              </p>
            </>
          )}

          <div className="basemap-note">Base: IGN Argenmap</div>
        </div>
      )}
    </div>
  );
}
