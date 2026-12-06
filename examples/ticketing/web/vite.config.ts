import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev setup: the web server (`npm run dev:server`, port 3000) serves /api — the overview
// endpoint itself and a proxy to the API gateway for everything else. Vite forwards /api to it.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: "http://localhost:3000", changeOrigin: true },
    },
  },
});
