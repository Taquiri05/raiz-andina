import { defineConfig, devices } from "@playwright/test";
import path from "path";
import { fileURLToPath } from "url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

// Variables locales de los E2E (por ejemplo MP_PUBLIC_KEY_TEST) desde frontend/.env.local, SOLO si el archivo existe.
// Las variables ya definidas en el entorno tienen prioridad (loadEnvFile no las pisa). Vite carga .env.local solo para
// variables VITE_*, por eso los E2E necesitan este mecanismo propio (sin dependencias nuevas; Node >= 20.12).
try {
  process.loadEnvFile(path.resolve(__dirname, ".env.local"));
} catch (error) {
  if (error?.code !== "ENOENT") throw error;
}
const backendPython =
  process.env.PLAYWRIGHT_BACKEND_PYTHON ||
  (process.platform === "win32"
    ? path.resolve(__dirname, "../backend/venv/Scripts/python.exe")
    : "python");
const flaskConfig = process.env.PLAYWRIGHT_FLASK_ENV || "development";
const usarFakeRedisLocal = process.env.CI ? "" : "1";

// Base de los E2E: por defecto `raiz_andina_e2e` (se reinicia en cada corrida, antes de arrancar el backend).
// Solo PW_E2E_DB=0 usa la base de desarrollo, sin reinicio automático. El valor se fija aquí, en el proceso
// principal, para que el globalSetup y los workers lo hereden.
const usarBaseE2E = process.env.PW_E2E_DB !== "0";
process.env.PW_E2E_DB = usarBaseE2E ? "1" : "0";
const BASE_E2E = "raiz_andina_e2e";
const backendCwd = path.resolve(__dirname, "../backend");
const arranqueBackend = `"${backendPython}" -c "from app import create_app; from app.extensions import socketio; socketio.run(create_app('${flaskConfig}'), host='127.0.0.1', port=5000, allow_unsafe_werkzeug=True, use_reloader=False)"`;
// El reinicio va ENCADENADO antes del arranque: Playwright inicia el webServer ANTES del globalSetup, así que
// vaciar tablas después dejaría al backend ya levantado sobre una base que cambia. Con `&&`, si el reinicio falla
// el backend no arranca. (Playwright usa `shell: true`: cmd.exe en Windows, sh en Linux/macOS; ambos aceptan `&&`.)
const comandoBackend = usarBaseE2E
  ? `"${backendPython}" scripts/reiniciar_base_e2e.py && ${arranqueBackend}`
  : arranqueBackend;

// Una carpeta por corrida (PW_RUN_ID, fijado una vez en el proceso principal): conserva la evidencia de
// corridas anteriores en lugar de borrar `test-results/` cada vez.
process.env.PW_RUN_ID ??= new Date().toISOString().replace(/[-:T]/g, "").slice(0, 14);
const runId = process.env.PW_RUN_ID;

/**
 * E2E contra el backend y el frontend reales (Flask + MySQL/Redis y Vite),
 * no contra mocks — usa las cuentas semilla de backend/seed.py. Si ya
 * tienes ambos corriendo (los comandos de siempre: `python run.py` en
 * backend/, `npm run dev` en frontend/), Playwright reutiliza el frontend (el backend
 * solo si PW_E2E_DB=0: con la base E2E siempre levanta el suyo); si no, inicia ambos para la prueba y los apaga
 * al terminar. Werkzeug se habilita solo para este servidor local de E2E.
 */
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  // Los escenarios comparten MySQL y el límite de login por IP; no son aislables en paralelo.
  // Un worker conserva toda la cobertura y hace la puerta E2E reproducible.
  workers: 1,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  outputDir: `test-results/${runId}`,
  reporter: [["list"], ["html", { open: "never", outputFolder: `playwright-report/${runId}` }]],
  globalSetup: "./e2e/global-setup.js",
  timeout: 30_000,

  use: {
    baseURL: "http://localhost:5173",
    headless: true,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    viewport: { width: 1280, height: 800 },
  },

  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
      testIgnore: /calidad-movil\.spec\.js/,
    },
    {
      name: "movil-360",
      testMatch: /calidad-movil\.spec\.js/,
      use: {
        browserName: "chromium",
        viewport: { width: 360, height: 740 },
        isMobile: true,
        hasTouch: true,
      },
    },
  ],

  webServer: [
    {
      command: comandoBackend,
      cwd: backendCwd,
      url: "http://localhost:5000/api/health",
      // Localmente la BD real no necesita Redis para una sola instancia.
      // CI conserva su Redis real para comprobar la configuración productiva.
      env: {
        ...process.env,
        SOCKETIO_MESSAGE_QUEUE: usarFakeRedisLocal ? "" : process.env.SOCKETIO_MESSAGE_QUEUE,
        USE_FAKE_REDIS: usarFakeRedisLocal,
        // Con la base E2E activa el backend se apunta a ella (lista cerrada en el backend, solo `development`).
        ...(usarBaseE2E ? { DB_NAME_OVERRIDE: BASE_E2E } : {}),
      },
      // Con la base E2E nunca se reutiliza un backend ya abierto: podría estar conectado a la base de desarrollo.
      reuseExistingServer: usarBaseE2E ? false : !process.env.CI,
      timeout: 60_000,
    },
    {
      command: "npm run dev",
      cwd: __dirname,
      url: "http://localhost:5173",
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
    },
  ],
});
