// Confirma la base del backend que atenderá las solicitudes de Playwright.
import { CLOUDINARY_DISPONIBLE, MOTIVO_SIN_CLOUDINARY } from "./helpers.js";

export default async function globalSetup() {
  if (!CLOUDINARY_DISPONIBLE) {
    console.warn(`[e2e] AVISO: ${MOTIVO_SIN_CLOUDINARY} (paso13, crear producto con imagen).`);
  }
  const respuesta = await fetch("http://127.0.0.1:5000/api/health", { signal: AbortSignal.timeout(5000) });
  const cuerpo = await respuesta.json().catch(() => ({}));
  if (respuesta.status !== 200 || cuerpo.database !== "raiz_andina_e2e") {
    throw new Error("La API debe responder HTTP 200 y confirmar la base raiz_andina_e2e.");
  }
  console.log("[e2e] Backend conectado a raiz_andina_e2e.");
}
