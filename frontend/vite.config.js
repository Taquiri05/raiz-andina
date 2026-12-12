import { isIP } from "node:net";
import path from "node:path";
import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

const VARIABLES_PUBLICAS = new Set([
  "VITE_API_URL",
  "VITE_MP_PUBLIC_KEY",
  "VITE_MP_MODO_PRUEBA",
  "VITE_NOMINATIM_EMAIL",
]);

function apiPublica(env) {
  if (Object.keys(env).some((nombre) => !VARIABLES_PUBLICAS.has(nombre))) {
    throw new Error("El build público solo admite las variables VITE_* de frontend/.env.example.");
  }

  const api = URL.parse(env.VITE_API_URL ?? "");
  const host = api?.hostname.toLowerCase().replace(/\.$/, "").replace(/^\[|\]$/g, "");
  if (
    api?.protocol !== "https:" ||
    !host?.includes(".") ||
    isIP(host) ||
    /(?:^|\.)(?:localhost|local|internal)$/i.test(host) ||
    api.pathname !== "/api" ||
    api.username || api.password || api.search || api.hash ||
    env.VITE_API_URL !== api.origin + "/api"
  ) {
    throw new Error("VITE_API_URL debe ser una URL HTTPS pública que termine exactamente en /api.");
  }
  return api.origin;
}

function cabecerasPages(origenApi) {
  const origenSocket = origenApi.replace(/^https:/, "wss:");
  const mercadoPago = "https://*.mercadopago.com https://*.mercadopago.com.pe https://*.mercadolibre.com https://*.mercadolibre.com.pe https://*.mlstatic.com";
  const politica = [
    "default-src 'self'",
    "base-uri 'self'",
    "object-src 'none'",
    "frame-ancestors 'none'",
    "form-action 'self'",
    "script-src 'self' https://sdk.mercadopago.com https://*.mlstatic.com",
    "style-src 'self' 'unsafe-inline'",
    "font-src 'self'",
    "img-src 'self' data: blob: https://res.cloudinary.com " + mercadoPago,
    "connect-src 'self' " + origenApi + " " + origenSocket + " https://nominatim.openstreetmap.org " + mercadoPago,
    "frame-src " + mercadoPago,
  ].join("; ");
  return {
    name: "cabeceras-cloudflare-pages",
    generateBundle() {
      this.emitFile({
        type: "asset",
        fileName: "_headers",
        source: [
          "/*",
          "  X-Content-Type-Options: nosniff",
          "  X-Frame-Options: DENY",
          "  Referrer-Policy: strict-origin-when-cross-origin",
          "  Content-Security-Policy-Report-Only: " + politica,
          "",
          ...["/", "/index.html", "/checkout/*", "/pedido/*", "/takeaway/*", "/raiz-release.json"]
            .flatMap((ruta) => [ruta, "  Cache-Control: no-cache", ""]),
        ].join("\n"),
      });
    },
  };
}

export default defineConfig(({ command, mode }) => {
  const publico = command === "build" && (mode === "public" || process.env.CF_PAGES === "1");
  const plugins = [react()];
  if (publico) {
    const env = loadEnv(mode, process.cwd(), "VITE_");
    plugins.push(cabecerasPages(apiPublica(env)));
  }

  return {
    plugins,
    resolve: {
      alias: {
        "@": path.resolve(__dirname, "./src"),
      },
    },
    server: {
      port: 5173,
      proxy: {
        "/api": {
          target: "http://localhost:5000",
          changeOrigin: true,
        },
      },
    },
  };
});
