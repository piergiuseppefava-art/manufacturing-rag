import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Where the API runs; override with API_URL=... when it is not on this machine.
const api = process.env.API_URL ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // The page calls /api/...; the dev server passes that on to the API, so
    // the browser never makes a cross-origin request.
    proxy: {
      "/api": { target: api, rewrite: (path) => path.replace(/^\/api/, "") },
    },
  },
});
