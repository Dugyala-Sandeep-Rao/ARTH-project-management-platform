import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// In development the API is proxied, so the client always talks to a relative
// /api/v1 URL - the same URL nginx serves in the Docker image.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: process.env.VITE_PROXY_TARGET || "http://localhost:8000", changeOrigin: true },
    },
  },
});
