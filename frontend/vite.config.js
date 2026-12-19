import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwind from "@tailwindcss/vite";
import ssl from "@vitejs/plugin-basic-ssl";
export default defineConfig(({ mode }) => ({ plugins: [react(), tailwind(), mode === "phone" && ssl()], server: { proxy: { "/api": "http://127.0.0.1:8000", "/ws": { target: "ws://127.0.0.1:8000", ws: true } } } }));
