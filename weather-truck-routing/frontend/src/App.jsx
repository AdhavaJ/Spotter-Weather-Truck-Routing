import { useState } from "react";
import RouteForm from "./components/RouteForm";
import RouteCard from "./components/RouteCard";
import MapView from "./components/MapView";
import CheckpointTable from "./components/CheckpointTable";
import { planRoute, extractErrorMessage } from "./api";
import "./styles/app.css";

export default function App() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [plan, setPlan] = useState(null);
  const [selectedIndex, setSelectedIndex] = useState(0);

  async function handleSubmit(formValues) {
    setLoading(true);
    setError(null);
    try {
      const data = await planRoute(formValues);
      setPlan(data);
      setSelectedIndex(data.recommended_route_index);
    } catch (err) {
      setError(extractErrorMessage(err));
      setPlan(null);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="app-header__title">
          <span className="app-header__icon">🚚</span>
          <div>
            <h1>RoadAhead</h1>
            <p>Weather-aware route planning for over-the-road freight</p>
          </div>
        </div>
      </header>

      <main className="app-main">
        <aside className="sidebar">
          <RouteForm onSubmit={handleSubmit} loading={loading} />

          {error && <div className="alert alert--error">{error}</div>}

          {plan && (
            <div className="trip-meta">
              <div>
                <span className="trip-meta__label">From</span>
                {plan.origin.name}
              </div>
              <div>
                <span className="trip-meta__label">To</span>
                {plan.destination.name}
              </div>
              <div>
                <span className="trip-meta__label">Departs</span>
                {new Date(plan.departure_time).toLocaleString()}
              </div>
              <div>
                <span className="trip-meta__label">Load</span>
                {Number(plan.load_weight_lb).toLocaleString()} lb
              </div>
            </div>
          )}

          {plan && (
            <div className="route-cards">
              {plan.routes.map((route, idx) => (
                <RouteCard
                  key={idx}
                  route={route}
                  index={idx}
                  isRecommended={idx === plan.recommended_route_index}
                  isSelected={idx === selectedIndex}
                  onSelect={setSelectedIndex}
                />
              ))}
            </div>
          )}

          {plan && (
            <div className="recommendation-box">
              <h3>Why Route {plan.recommended_route_index + 1} is recommended</h3>
              <ul>
                {plan.recommendation_reasoning.map((reason, i) => (
                  <li key={i}>{reason}</li>
                ))}
              </ul>
            </div>
          )}
        </aside>

        <section className="main-panel">
          {!plan && !loading && (
            <div className="empty-state">
              <p>Enter a trip on the left to see route options, weather risk, and a live corridor heatmap.</p>
            </div>
          )}

          {loading && (
            <div className="empty-state">
              <div className="spinner" />
              <p>Fetching routes, forecasting the corridor, and scoring weather risk...</p>
            </div>
          )}

          {plan && !loading && (
            <>
              <MapView
                routes={plan.routes}
                recommendedIndex={plan.recommended_route_index}
                selectedIndex={selectedIndex}
                heatmap={plan.heatmap}
              />
              <CheckpointTable route={plan.routes[selectedIndex]} />
            </>
          )}
        </section>
      </main>
    </div>
  );
}
