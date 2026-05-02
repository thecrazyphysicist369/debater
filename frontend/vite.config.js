import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 3000,
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
      "/audio": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
      "/voice-samples": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
});
