import react from "@vitejs/plugin-react";
import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";

export default defineConfig(({ mode }) => {
  // In development the browser talks to Vite, and Vite forwards /api to the
  // backend. That keeps everything on one origin, so no CORS setup is needed.
  // Vite does not put .env values on process.env for this file, so load them.
  const env = { ...loadEnv(mode, process.cwd(), ""), ...process.env };
  const backend = env.VITE_PROXY_TARGET || "http://localhost:8000";
  const port = Number(env.VITE_PORT || 3000);
  return {
    plugins: [react()],
    server: {
      port: port,
      proxy: { "/api": { target: backend, changeOrigin: true } },
    },
    test: {
      environment: "jsdom",
      globals: true,
      setupFiles: ["./src/test/setup.ts"],
      css: false,
      restoreMocks: true,
    },
  };
});
