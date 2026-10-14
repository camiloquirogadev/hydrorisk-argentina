// Colores por nivel de riesgo (paleta cartográfica terrosa; ver docs/risk-model.md).
export const RISK_COLORS = {
  bajo: "#3f7a52",
  moderado: "#d9a531",
  alto: "#cf6b2b",
  critico: "#a83246",
} as const;

export type RiskLevel = keyof typeof RISK_COLORS;

// Un departamento sin índice calculado NO se pinta de verde: se pinta gris.
// El modelo exige mostrar "sin dato" antes que inventar un valor bajo.
export const NO_DATA_COLOR = "#b9b3a6";

export function levelFromScore(score: number): RiskLevel {
  if (score < 25) return "bajo";
  if (score < 50) return "moderado";
  if (score < 75) return "alto";
  return "critico";
}

export function colorForLevel(level: RiskLevel | null | undefined): string {
  return level ? RISK_COLORS[level] : NO_DATA_COLOR;
}

// Expresión data-driven de MapLibre para el color del coropleta.
// El `case` de afuera atrapa los departamentos sin puntaje: si `total_score`
// no está (o es null), gris, nunca el color del escalón más bajo.
export const fillColorExpression: unknown[] = [
  "case",
  ["!", ["has", "total_score"]], NO_DATA_COLOR,
  ["==", ["get", "total_score"], null], NO_DATA_COLOR,
  [
    "step",
    ["to-number", ["get", "total_score"]],
    RISK_COLORS.bajo,
    25, RISK_COLORS.moderado,
    50, RISK_COLORS.alto,
    75, RISK_COLORS.critico,
  ],
];
