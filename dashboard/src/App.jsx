import { useState } from "react";
import { login } from "./api.js";
import MapView from "./MapView.jsx";
import { useAgentSocket } from "./useAgentSocket.js";

export default function App() {
  const [token, setToken] = useState(null);
  const { agents, connected } = useAgentSocket(token);

  if (!token) return <LoginForm onToken={setToken} />;

  const count = Object.keys(agents).length;
  return (
    <div className="app">
      <header className="bar">
        <strong>Field Ops — Live</strong>
        <span className={`dot ${connected ? "on" : "off"}`} />
        <span>{connected ? "connected" : "reconnecting…"}</span>
        <span className="spacer" />
        <span>{count} agent{count === 1 ? "" : "s"} online</span>
        <span className="legend">
          <i style={{ background: "#22c55e" }} /> fresh
          <i style={{ background: "#f59e0b" }} /> stale
          <i style={{ background: "#ef4444" }} /> lost
        </span>
      </header>
      <div className="map"><MapView agents={agents} /></div>
    </div>
  );
}

function LoginForm({ onToken }) {
  const [email, setEmail] = useState("asha@fieldops.dev");
  const [password, setPassword] = useState("password123");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onToken(await login(email, password));
    } catch {
      setError("Login failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="login" onSubmit={submit}>
      <h2>Dashboard sign in</h2>
      <input value={email} onChange={(e) => setEmail(e.target.value)} placeholder="email" />
      <input
        type="password"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        placeholder="password"
      />
      {error && <p className="err">{error}</p>}
      <button disabled={busy}>{busy ? "…" : "Sign in"}</button>
    </form>
  );
}
