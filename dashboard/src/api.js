// Minimal auth helper. The dashboard needs an access token to open the WS.
import { API_URL } from "./config.js";

export async function login(email, password) {
  // Backend uses OAuth2PasswordRequestForm -> form-encoded, field name "username".
  const body = new URLSearchParams({ username: email, password });
  const res = await fetch(`${API_URL}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body,
  });
  if (!res.ok) throw new Error("Login failed");
  const data = await res.json();
  return data.access_token;
}
