import { useState } from "react";

function defaultDepartureLocal() {
  // Default to "now, rounded up to the next hour" in the browser's local time,
  // formatted for a <input type="datetime-local">.
  const d = new Date();
  d.setMinutes(0, 0, 0);
  d.setHours(d.getHours() + 1);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:00`;
}

export default function RouteForm({ onSubmit, loading }) {
  const [origin, setOrigin] = useState("Chicago, IL");
  const [destination, setDestination] = useState("Indianapolis, IN");
  const [departureLocal, setDepartureLocal] = useState(defaultDepartureLocal());
  const [loadWeight, setLoadWeight] = useState(42000);
  const [formError, setFormError] = useState(null);

  function handleSubmit(e) {
    e.preventDefault();
    setFormError(null);

    if (!origin.trim() || !destination.trim()) {
      setFormError("Please enter both an origin and a destination.");
      return;
    }
    if (!departureLocal) {
      setFormError("Please choose a departure date and time.");
      return;
    }
    const weight = Number(loadWeight);
    if (Number.isNaN(weight) || weight < 0) {
      setFormError("Load weight must be a non-negative number.");
      return;
    }

    // datetime-local has no timezone info -- treat it as the browser's local
    // time and convert to a proper ISO-8601 instant for the backend.
    const departureIso = new Date(departureLocal).toISOString();

    onSubmit({ origin: origin.trim(), destination: destination.trim(), departureTime: departureIso, loadWeightLb: weight });
  }

  return (
    <form className="route-form" onSubmit={handleSubmit}>
      <div className="form-row">
        <label htmlFor="origin">Origin</label>
        <input
          id="origin"
          type="text"
          placeholder="e.g. Chicago, IL"
          value={origin}
          onChange={(e) => setOrigin(e.target.value)}
          disabled={loading}
        />
      </div>

      <div className="form-row">
        <label htmlFor="destination">Destination</label>
        <input
          id="destination"
          type="text"
          placeholder="e.g. Indianapolis, IN"
          value={destination}
          onChange={(e) => setDestination(e.target.value)}
          disabled={loading}
        />
      </div>

      <div className="form-row-pair">
        <div className="form-row">
          <label htmlFor="departure">Departure date &amp; time</label>
          <input
            id="departure"
            type="datetime-local"
            value={departureLocal}
            onChange={(e) => setDepartureLocal(e.target.value)}
            disabled={loading}
          />
        </div>

        <div className="form-row">
          <label htmlFor="load">Load weight (lb)</label>
          <input
            id="load"
            type="number"
            min="0"
            step="500"
            value={loadWeight}
            onChange={(e) => setLoadWeight(e.target.value)}
            disabled={loading}
          />
        </div>
      </div>

      {formError && <div className="form-error">{formError}</div>}

      <button type="submit" className="btn-primary" disabled={loading}>
        {loading ? "Planning route..." : "Plan safest route"}
      </button>
    </form>
  );
}
