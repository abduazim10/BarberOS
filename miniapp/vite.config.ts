import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// В разработке Mini App и API живут на одном адресе: Vite пересылает /api и /media
// в Django (localhost:8000). Так не нужен CORS, и хватает одного HTTPS-туннеля для Telegram.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    host: "127.0.0.1",
    // Telegram открывает Mini App через HTTPS-туннель с чужим именем хоста.
    allowedHosts: true,
    proxy: {
      "/api": { target: "http://127.0.0.1:8000", changeOrigin: true },
      "/media": { target: "http://127.0.0.1:8000", changeOrigin: true },
    },
  },
  test: {
    environment: "node",
  },
});
