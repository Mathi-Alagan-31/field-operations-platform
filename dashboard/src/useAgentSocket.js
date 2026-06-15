// useAgentSocket — owns the WebSocket lifecycle and the in-memory agent map.
//
// PROTOCOL (matches backend app/services/ws_manager.py):
//   On connect the server sends ONE  { type: "snapshot", agents: [...] }  message
//   (every agent currently in the Redis cache), then a stream of
//   { type: "agent_update", agent_id, latitude, longitude, recorded_at }.
//
// We keep agents in a useRef Map (not state) so high-frequency updates don't
// trigger a render each; a light interval flushes the ref into state for redraw.
// This is the standard pattern for high-throughput realtime UIs.
import { useEffect, useRef, useState } from "react";
import { WS_URL } from "./config.js";

export function useAgentSocket(token) {
  const [agents, setAgents] = useState({}); // agent_id -> {latitude, longitude, recorded_at, receivedAt}
  const [connected, setConnected] = useState(false);
  const agentsRef = useRef({});
  const wsRef = useRef(null);

  useEffect(() => {
    if (!token) return;

    let closedByUs = false;
    let reconnectTimer = null;

    const connect = () => {
      const ws = new WebSocket(`${WS_URL}/ws/dashboard?token=${encodeURIComponent(token)}`);
      wsRef.current = ws;

      ws.onopen = () => setConnected(true);

      ws.onmessage = (evt) => {
        const msg = JSON.parse(evt.data);
        const now = Date.now();
        if (msg.type === "snapshot") {
          const next = {};
          for (const a of msg.agents) next[a.agent_id] = { ...a, receivedAt: now };
          agentsRef.current = next;
        } else if (msg.type === "agent_update") {
          agentsRef.current = {
            ...agentsRef.current,
            [msg.agent_id]: { ...msg, receivedAt: now },
          };
        }
      };

      ws.onclose = () => {
        setConnected(false);
        if (!closedByUs) {
          // Reconnect after a short delay (the server restarted, network blip, etc.)
          reconnectTimer = setTimeout(connect, 2000);
        }
      };

      ws.onerror = () => ws.close();
    };

    connect();

    // Flush the ref into render state ~2x/sec so the map redraws (and freshness
    // colours re-evaluate) without a render per inbound message.
    const flush = setInterval(() => setAgents({ ...agentsRef.current }), 500);

    return () => {
      closedByUs = true;
      clearInterval(flush);
      if (reconnectTimer) clearTimeout(reconnectTimer);
      wsRef.current?.close();
    };
  }, [token]);

  return { agents, connected };
}
