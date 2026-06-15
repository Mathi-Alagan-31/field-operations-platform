import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev server on :3000. The backend's CORS allows all origins in DEBUG mode.
export default defineConfig({
  plugins: [react()],
  server: { port: 3000 },
});
