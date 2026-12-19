import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Mini App живёт на /app/, а корень домена занимает сайт (решение D44).
// В разработке всё на одном адресе: Vite отдаёт /app/, а остальное (/api, /media, сайт,
// /static) пересылает в Django (localhost:8000). Так не нужен CORS и хватает одного туннеля.
export default defineConfig({
  base: "/app/",
  plugins: [react()],
  server: {
    port: 5173,
    host: "127.0.0.1",
    // Telegram открывает Mini App через HTTPS-туннель с чужим именем хоста.
    allowedHosts: true,
    proxy: {
      "^/(?!app(/|$)).*": { target: "http://127.0.0.1:8000", changeOrigin: true },
    },
  },
  test: {
    environment: "node",
  },
});
