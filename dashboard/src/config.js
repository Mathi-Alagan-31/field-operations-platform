// Read config from Vite env (VITE_ prefix).
//
// Prod (served by nginx, same origin): both vars are "" -> we use relative API
// calls and derive an absolute ws:// / wss:// URL from the page origin.
// Dev (vite on :3000, api on :8000): set the vars in .env to the localhost URLs.
const envApi = import.meta.env.VITE_API_URL;
const envWs = import.meta.env.VITE_WS_URL;

// "" (same-origin) stays ""; unset falls back to the dev default.
export const API_URL = envApi !== undefined ? envApi : "http://localhost:8000";

function deriveWs() {
  if (envWs) return envWs;                 // explicit value wins
  if (envWs === "") {                      // same-origin prod build
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    return `${proto}//${window.location.host}`;
  }
  return "ws://localhost:8000";            // dev default
}
export const WS_URL = deriveWs();

// Freshness thresholds (ms) for the marker colours. Mirrors the backend's 90s TTL:
// past STALE_MS an agent would have fallen out of the Redis cache entirely.
export const FRESH_MS = 45_000; // green:  pinged within ~1.5 intervals
export const STALE_MS = 90_000; // amber:  within TTL;  red: beyond TTL
