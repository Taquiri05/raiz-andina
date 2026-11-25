// Verifica, con el backend ya arrancado, a qué base está conectado. No reinicia nada (el reinicio va encadenado
// en el comando del webServer, antes de arrancar el backend). Si PW_E2E_DB=1 y la base no es raiz_andina_e2e, aborta.
import { CLOUDINARY_DISPONIBLE, MOTIVO_SIN_CLOUDINARY } from "./helpers.js";

export default async function globalSetup() {
  if (!(process.env.MP_PUBLIC_KEY_TEST || "").trim()) {
    console.warn("[e2e] AVISO: falta MP_PUBLIC_KEY_TEST; los specs @mp se omiten. Defínela en frontend/.env.local (plantilla: frontend/.env.example).");
  }
  if (!CLOUDINARY_DISPONIBLE) {
    console.warn(`[e2e] AVISO: ${MOTIVO_SIN_CLOUDINARY} (paso13, crear producto con imagen).`);
  }
  if (process.env.PW_E2E_DB === "0") {
    console.log("[e2e] PW_E2E_DB=0: se usa la base de desarrollo, sin reinicio automático.");
    return;
  }
  const respuesta = await fetch("http://127.0.0.1:5000/api/health");
  const cuerpo = await respuesta.json().catch(() => ({}));
  if (cuerpo.database !== "raiz_andina_e2e") {
    throw new Error(
      `El backend no está conectado a raiz_andina_e2e (health.database=${JSON.stringify(cuerpo.database)}). ` +
        "Se aborta para no ensuciar otra base."
    );
  }
  console.log("[e2e] Backend conectado a raiz_andina_e2e.");
}
