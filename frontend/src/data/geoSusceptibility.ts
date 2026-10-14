/**
 * Susceptibilidad geográfica: la parte del índice que no depende de la lluvia
 * (HAND, anegamiento, proximidad a ríos, pendiente, exposición y cobertura
 * del suelo), con los mismos pesos.
 *
 * La genera pipeline/export_frontend.py en public/geo-susceptibility.json, así
 * que el visor la muestra aunque el backend no esté disponible. No cambia día a
 * día: solo cuando se recalculan los factores estáticos.
 */

export type GeoFactor = "hand" | "waterway" | "slope" | "exposure" | "ponding" | "landcover";

export type GeoEntry = {
  score: number | null;
  pt: [number, number] | null; // punto representativo (lon, lat)
  scores: Record<GeoFactor, number | null>;
  missing: GeoFactor[];
  raw: {
    hand_m: number | null;
    near_water_pct: number | null;
    depression_pct: number | null;
    urban_pct: number | null;
    woody_loss_pp: number | null;
    slope_deg: number | null;
    elevation_m: number | null;
    population: number | null;
  };
};

export type GeoFile = {
  generated: string;
  model_version: string;
  departments: Record<string, GeoEntry>;
};

// Escala secuencial de un solo tono: no compite con los colores de riesgo
// (verde → rojo) ni con los azules de El Niño.
export const GEO_CLASSES = [
  { min: 0, label: "Muy baja (0–19)", color: "#ece4f1" },
  { min: 20, label: "Baja (20–39)", color: "#c6b0da" },
  { min: 40, label: "Media (40–59)", color: "#9a7bbd" },
  { min: 60, label: "Alta (60–79)", color: "#6a4797" },
  { min: 80, label: "Muy alta (80–100)", color: "#3b215f" },
] as const;

export const GEO_NO_DATA = "#b9b3a6";

export function geoColor(score: number | null | undefined): string {
  if (score == null) return GEO_NO_DATA;
  let c: string = GEO_CLASSES[0].color;
  for (const k of GEO_CLASSES) if (score >= k.min) c = k.color;
  return c;
}

export function geoLabel(score: number | null | undefined): string {
  if (score == null) return "Sin dato";
  let l: string = GEO_CLASSES[0].label;
  for (const k of GEO_CLASSES) if (score >= k.min) l = k.label;
  return l.replace(/ \(.*\)$/, "");
}

export const geoColorExpression: unknown[] = [
  "case",
  ["!", ["has", "geo_score"]], GEO_NO_DATA,
  ["==", ["get", "geo_score"], null], GEO_NO_DATA,
  [
    "step",
    ["to-number", ["get", "geo_score"]],
    GEO_CLASSES[0].color,
    ...GEO_CLASSES.slice(1).flatMap((k) => [k.min, k.color]),
  ],
];

// Símbolos proporcionales de población: el ÁREA del círculo es proporcional a
// la población, así que el radio crece con la raíz cuadrada. El factor depende
// del zoom para que los círculos acompañen la escala del mapa.
const POP_ZOOMS: [number, number][] = [[3, 0.011], [8, 0.045]];

export function popRadius(pop: number, zoom: number): number {
  const [[z0, f0], [z1, f1]] = POP_ZOOMS;
  const t = Math.min(1, Math.max(0, (zoom - z0) / (z1 - z0)));
  return Math.sqrt(pop) * (f0 + t * (f1 - f0));
}

export const popRadiusExpression: unknown[] = [
  "interpolate", ["linear"], ["zoom"],
  ...POP_ZOOMS.flatMap(([z, f]) => [z, ["*", ["sqrt", ["get", "pop"]], f]]),
];
