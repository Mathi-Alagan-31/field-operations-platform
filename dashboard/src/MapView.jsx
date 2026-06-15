// Leaflet map with one colour-coded circle per live agent.
//
// Colour encodes freshness (how long since the last ping), which is a direct
// visual of the backend's staleness model:
//   green  : pinged < 45s ago   (healthy, ~1.5 ping intervals)
//   amber  : 45-90s             (a ping or two missed)
//   red    : > 90s              (beyond the Redis TTL — would have dropped from cache)
import { CircleMarker, MapContainer, Popup, TileLayer } from "react-leaflet";
import { FRESH_MS, STALE_MS } from "./config.js";

// Default map centre — Bengaluru. Change to your demo region.
const CENTER = [12.9716, 77.5946];

function colorFor(receivedAt) {
  const age = Date.now() - receivedAt;
  if (age < FRESH_MS) return "#22c55e"; // green
  if (age < STALE_MS) return "#f59e0b"; // amber
  return "#ef4444"; // red
}

export default function MapView({ agents }) {
  const list = Object.values(agents);
  return (
    <MapContainer center={CENTER} zoom={12} style={{ height: "100%", width: "100%" }}>
      <TileLayer
        attribution='&copy; OpenStreetMap contributors'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      {list.map((a) => (
        <CircleMarker
          key={a.agent_id}
          center={[a.latitude, a.longitude]}
          radius={9}
          pathOptions={{
            color: colorFor(a.receivedAt),
            fillColor: colorFor(a.receivedAt),
            fillOpacity: 0.8,
          }}
        >
          <Popup>
            <b>Agent {a.agent_id}</b>
            <br />
            {a.latitude.toFixed(5)}, {a.longitude.toFixed(5)}
            <br />
            last ping: {new Date(a.recorded_at).toLocaleTimeString()}
          </Popup>
        </CircleMarker>
      ))}
    </MapContainer>
  );
}
