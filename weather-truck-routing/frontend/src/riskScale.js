// Mirrors backend/routeplanner/services/risk.py's RiskLevel enum + colors.
// Kept as a single source of truth for the whole frontend (map markers,
// route cards, checkpoint table, heatmap) so the color <-> meaning mapping
// never drifts between components.

export const RISK_LEVELS = [
  { rank: 0, key: "low", label: "Low", color: "#2e8b57" }, // sea green
  { rank: 1, key: "moderate", label: "Moderate", color: "#d4a017" }, // amber
  { rank: 2, key: "high", label: "High", color: "#e8622c" }, // orange
  { rank: 3, key: "severe", label: "Severe", color: "#c0202e" }, // red
  { rank: 4, key: "no_travel", label: "No Travel", color: "#3a1230" }, // near-black maroon
];

export function colorForRank(rank) {
  const level = RISK_LEVELS[Math.max(0, Math.min(RISK_LEVELS.length - 1, rank))];
  return level.color;
}

export function labelForRank(rank) {
  const level = RISK_LEVELS[Math.max(0, Math.min(RISK_LEVELS.length - 1, rank))];
  return level.label;
}
