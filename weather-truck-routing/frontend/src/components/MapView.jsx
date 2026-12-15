import { useEffect, useMemo, useState } from "react";
import { MapContainer, TileLayer, Polyline, CircleMarker, Popup, Tooltip, useMap } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { colorForRank, labelForRank } from "../riskScale";

// GeoJSON LineString coordinates are [lon, lat]; Leaflet wants [lat, lon].
function toLatLngs(geometry) {
  return geometry.coordinates.map(([lon, lat]) => [lat, lon]);
}

function routeBounds(routes) {
  const all = routes.flatMap((r) => toLatLngs(r.geometry));
  const lats = all.map((p) => p[0]);
  const lons = all.map((p) => p[1]);
  return [
    [Math.min(...lats), Math.min(...lons)],
    [Math.max(...lats), Math.max(...lons)],
  ];
}

function HeatmapLayer({ points, hourOffset }) {
  return points.map((point, i) => {
    const hourData = point.hours[hourOffset];
    if (!hourData) return null;
    const color = colorForRank(hourData.risk_rank);
    return (
      <CircleMarker
        key={i}
        center={[point.lat, point.lon]}
        radius={16}
        pathOptions={{ color, fillColor: color, fillOpacity: 0.28, opacity: 0, weight: 0 }}
      >
        <Tooltip direction="top" opacity={0.9}>
          <div>
            <strong>{labelForRank(hourData.risk_rank)}</strong>
            <br />
            Wind {hourData.wind_mph} mph &middot; Rain {hourData.rain_in_hr}&quot;/hr &middot; Snow{" "}
            {hourData.snow_in_hr}&quot;/hr
          </div>
        </Tooltip>
      </CircleMarker>
    );
  });
}

function FitToRoute({ latlngs }) {
  const map = useMap();
  useEffect(() => {
    if (latlngs.length > 0) {
      map.fitBounds(latlngs, { padding: [30, 30] });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [latlngs]);
  return null;
}

export default function MapView({ routes, recommendedIndex, selectedIndex, heatmap }) {
  const [hourOffset, setHourOffset] = useState(0);
  const [showHeatmap, setShowHeatmap] = useState(true);

  const bounds = useMemo(() => routeBounds(routes), [routes]);
  const selectedRoute = routes[selectedIndex];

  const targetTime = useMemo(() => {
    const point = heatmap.points[0];
    if (!point || !point.hours[hourOffset]) return null;
    return new Date(point.hours[hourOffset].time);
  }, [heatmap, hourOffset]);

  return (
    <div className="map-wrap">
      <MapContainer bounds={bounds} boundsOptions={{ padding: [30, 30] }} className="leaflet-container">
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        <FitToRoute latlngs={toLatLngs(selectedRoute.geometry)} />

        {showHeatmap && <HeatmapLayer points={heatmap.points} hourOffset={hourOffset} />}

        {routes.map((route, idx) => {
          const isSelected = idx === selectedIndex;
          return (
            <Polyline
              key={idx}
              positions={toLatLngs(route.geometry)}
              pathOptions={{
                color: idx === recommendedIndex ? "#1d6ae5" : "#9aa3af",
                weight: isSelected ? 5 : 3,
                opacity: isSelected ? 0.95 : 0.55,
                dashArray: idx === recommendedIndex ? undefined : "6 6",
              }}
            />
          );
        })}

        {selectedRoute.checkpoints.map((cp) => (
          <CircleMarker
            key={cp.seq}
            center={[cp.lat, cp.lon]}
            radius={cp.seq === 0 || cp.seq === selectedRoute.checkpoints.length - 1 ? 8 : 6}
            pathOptions={{
              color: "#1f2430",
              weight: 1.5,
              fillColor: colorForRank(cp.risk_rank),
              fillOpacity: 0.95,
            }}
          >
            <Popup>
              <div className="cp-popup">
                <strong>Mile {cp.distance_miles}</strong>
                <div>ETA: {new Date(cp.eta).toLocaleString()}</div>
                <div>Wind: {cp.wind_mph} mph</div>
                <div>Rain: {cp.rain_in_hr} in/hr</div>
                <div>Snow: {cp.snow_in_hr} in/hr</div>
                <div style={{ color: colorForRank(cp.risk_rank), fontWeight: 600 }}>{cp.risk_label}</div>
              </div>
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>

      <div className="map-controls">
        <div className="map-controls__row">
          <label htmlFor="hour-slider">
            Weather forecast at: <strong>{targetTime ? targetTime.toLocaleString(undefined, { weekday: "short", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }) : "--"}</strong>{" "}
            <span className="hour-offset-pill">+{hourOffset}h</span>
          </label>
          <input
            id="hour-slider"
            type="range"
            min={0}
            max={heatmap.max_hour_offset}
            value={hourOffset}
            onChange={(e) => setHourOffset(Number(e.target.value))}
          />
        </div>
        <div className="map-controls__row map-controls__row--toggle">
          <label className="checkbox-label">
            <input type="checkbox" checked={showHeatmap} onChange={(e) => setShowHeatmap(e.target.checked)} />
            Show weather heatmap
          </label>
          <Legend />
        </div>
      </div>
    </div>
  );
}

function Legend() {
  const items = [
    { label: "Low", rank: 0 },
    { label: "Moderate", rank: 1 },
    { label: "High", rank: 2 },
    { label: "Severe", rank: 3 },
    { label: "No Travel", rank: 4 },
  ];
  return (
    <div className="legend">
      {items.map((item) => (
        <span key={item.rank} className="legend__item">
          <span className="legend__swatch" style={{ backgroundColor: colorForRank(item.rank) }} />
          {item.label}
        </span>
      ))}
    </div>
  );
}
