import { colorForRank } from "../riskScale";

function formatEta(iso) {
  const d = new Date(iso);
  return d.toLocaleString(undefined, {
    weekday: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function CheckpointTable({ route }) {
  return (
    <div className="checkpoint-table-wrap">
      <table className="checkpoint-table">
        <thead>
          <tr>
            <th>Mile</th>
            <th>ETA</th>
            <th>Wind</th>
            <th>Rain</th>
            <th>Snow</th>
            <th>Risk</th>
          </tr>
        </thead>
        <tbody>
          {route.checkpoints.map((cp) => (
            <tr key={cp.seq}>
              <td>{cp.distance_miles}</td>
              <td>{formatEta(cp.eta)}</td>
              <td>{cp.wind_mph} mph</td>
              <td>{cp.rain_in_hr}&quot;/hr</td>
              <td>{cp.snow_in_hr}&quot;/hr</td>
              <td>
                <span className="risk-pill" style={{ backgroundColor: colorForRank(cp.risk_rank) }}>
                  {cp.risk_label}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="table-note">
        Sampled every {route.sample_interval_miles} mi. Each checkpoint's risk reflects the forecast at the
        truck's estimated arrival time there.
      </p>
    </div>
  );
}
