import { colorForRank } from "../riskScale";

function formatDuration(minutes) {
  const h = Math.floor(minutes / 60);
  const m = Math.round(minutes % 60);
  return h > 0 ? `${h}h ${m}m` : `${m}m`;
}

export default function RouteCard({ route, index, isRecommended, isSelected, onSelect }) {
  return (
    <button
      type="button"
      className={`route-card ${isSelected ? "route-card--selected" : ""}`}
      onClick={() => onSelect(index)}
      style={{ borderLeftColor: colorForRank(route.max_risk_rank) }}
    >
      <div className="route-card__header">
        <span className="route-card__title">Route {index + 1}</span>
        {isRecommended && <span className="badge badge--recommended">Recommended</span>}
      </div>

      <div className="route-card__summary">{route.summary}</div>

      <div className="route-card__stats">
        <div>
          <strong>{route.distance_miles} mi</strong>
          <span>distance</span>
        </div>
        <div>
          <strong>{formatDuration(route.duration_minutes)}</strong>
          <span>travel time</span>
        </div>
        <div>
          <strong style={{ color: colorForRank(route.max_risk_rank) }}>{route.max_risk_level}</strong>
          <span>peak risk</span>
        </div>
      </div>

      <div className="route-card__risk-bar">
        <div className="risk-chip" title="Severe-risk miles">
          Severe: {route.severe_miles} mi
        </div>
        <div className="risk-chip" title="High-risk miles">
          High: {route.high_miles} mi
        </div>
        {route.no_travel_miles > 0 && (
          <div className="risk-chip risk-chip--danger" title="No-Travel miles">
            No-Travel: {route.no_travel_miles} mi
          </div>
        )}
      </div>
    </button>
  );
}
