/**
 * Capa de susceptibilidad a inundación bajo El Niño 2026-27.
 *
 * NO es el índice de riesgo ni se mezcla con él. Es una capa de contexto
 * climático, cualitativa y estática, con dos criterios explícitos:
 *
 *   1. Señal regional de El Niño. La teleconexión ENSO está documentada:
 *      en primavera-verano el evento deja lluvia por encima de lo normal en
 *      el Litoral y la región pampeana, y tiende a dejar condiciones más
 *      secas en Patagonia y Cuyo. La provincia define el nivel de base.
 *
 *   2. Corredor fluvial Paraná - Paraguay - Uruguay. Los departamentos con
 *      frente sobre esos ríos suman la crecida aguas arriba a la lluvia
 *      local, que es el mecanismo que efectivamente evacúa gente. Suben al
 *      nivel máximo.
 *
 * La lista de ribereños se escribe por código INDEC (no por nombre) para que
 * no dependa de la grafía de la capa del IGN.
 *
 * Evento de referencia: El Niño 2026-27, fuerte a muy fuerte según la NOAA
 * (CPC, 8/10/2026), con alta probabilidad de seguir hasta enero-marzo de 2027.
 * Ver docs/enso-2026.md.
 */

export type EnsoTier = "muy_alta" | "alta" | "moderada" | "baja";

export const ENSO_TIER_LABELS: Record<EnsoTier, string> = {
  muy_alta: "Muy alta — ribereña",
  alta: "Alta — Litoral",
  moderada: "Moderada — pampeana",
  baja: "Baja o sin señal",
};

export const ENSO_TIER_COLORS: Record<EnsoTier, string> = {
  muy_alta: "#1b3a6b",
  alta: "#3d6ea8",
  moderada: "#7fa6c9",
  baja: "#c7d4de",
};

/**
 * Departamentos con frente sobre el corredor Paraná - Paraguay - Uruguay.
 * Son los que combinan lluvia local con crecida de aguas arriba.
 */
const RIBERENOS: readonly number[] = [
  // Entre Ríos — frente sobre el Uruguay
  30028, 30015, 30008, 30098, 30056, 30063,
  // Entre Ríos — frente sobre el Paraná
  30070, 30084, 30021, 30105,
  // Corrientes — frente sobre el Paraná
  18049, 18070, 18091, 18007, 18042, 18021, 18133, 18077, 18014, 18084,
  // Corrientes — frente sobre el Uruguay
  18168, 18056, 18119, 18112, 18147,
  // Chaco — frente sobre el Paraná y el Paraguay
  22140, 22014, 22126, 22077,
  // Formosa — frente sobre el Paraguay y el Pilcomayo
  34014, 34021, 34049, 34042,
  // Misiones — frente sobre el Paraná
  54063, 54042, 54084, 54077, 54098, 54021, 54028,
  // Misiones — frente sobre el Uruguay
  54105, 54035, 54119,
  // Santa Fe — frente sobre el Paraná
  82049, 82098, 82035, 82063, 82105, 82119, 82084, 82028,
  // Buenos Aires — Paraná inferior y Delta
  6665, 6763, 6770, 6070, 6882, 6126, 6252, 6805, 6749,
];

const RIBERENOS_SET = new Set<number>(RIBERENOS);

/** Código de provincia INDEC -> nivel de base por señal regional de El Niño. */
const PROVINCE_TIER: Record<number, EnsoTier> = {
  18: "alta", // Corrientes
  22: "alta", // Chaco
  30: "alta", // Entre Ríos
  34: "alta", // Formosa
  54: "alta", // Misiones
  82: "alta", // Santa Fe

  2: "moderada", // CABA
  6: "moderada", // Buenos Aires
  14: "moderada", // Córdoba
  42: "moderada", // La Pampa
  86: "moderada", // Santiago del Estero

  10: "baja", // Catamarca
  26: "baja", // Chubut
  38: "baja", // Jujuy
  46: "baja", // La Rioja
  50: "baja", // Mendoza
  58: "baja", // Neuquén
  62: "baja", // Río Negro
  66: "baja", // Salta
  70: "baja", // San Juan
  74: "baja", // San Luis
  78: "baja", // Santa Cruz
  90: "baja", // Tucumán
  94: "baja", // Tierra del Fuego
};

export function ensoTier(departmentId: number): EnsoTier {
  if (RIBERENOS_SET.has(departmentId)) return "muy_alta";
  return PROVINCE_TIER[Math.floor(departmentId / 1000)] ?? "baja";
}

export function isRibereno(departmentId: number): boolean {
  return RIBERENOS_SET.has(departmentId);
}

/** Expresión de MapLibre: colorea por el nivel ya escrito en cada feature. */
export const ensoColorExpression: unknown[] = [
  "match",
  ["get", "enso_tier"],
  "muy_alta", ENSO_TIER_COLORS.muy_alta,
  "alta", ENSO_TIER_COLORS.alta,
  "moderada", ENSO_TIER_COLORS.moderada,
  ENSO_TIER_COLORS.baja,
];
