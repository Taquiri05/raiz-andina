import { useEffect, useState } from "react";
import { getErrorMessage } from "@/services/api";

const ESPERA_MAX_MS = 8000;
const INTERVALO_MS = 100;

/**
 * Espera a que `window.MercadoPago` exista. No inyecta su propio
 * `<script>`: `initMercadoPago()` de `@mercadopago/sdk-react` (llamado al
 * cargar `PagoPedidoPage`) ya carga `sdk.mercadopago.com/js/v2` — cargarlo
 * dos veces hace que el SDK loguee "MercadoPago has already been
 * initialized" y es innecesario.
 */
function esperarSdkGlobal() {
  if (window.MercadoPago) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const inicio = Date.now();
    const intervalo = setInterval(() => {
      if (window.MercadoPago) {
        clearInterval(intervalo);
        resolve();
      } else if (Date.now() - inicio > ESPERA_MAX_MS) {
        clearInterval(intervalo);
        reject(new Error("No se pudo cargar el SDK de Mercado Pago."));
      }
    }, INTERVALO_MS);
  });
}

/**
 * Instancia cruda del SDK.js de Mercado Pago (RF-PAG-01) — la usa el
 * formulario de Yape, que no es un Brick de `@mercadopago/sdk-react`
 * (Mercado Pago no lo renderiza automáticamente: hay que armar el formulario
 * de teléfono/OTP a mano y tokenizarlo con `mp.yape(...).create()`).
 */
export function useMercadoPagoSdk() {
  const [mp, setMp] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let activo = true;
    esperarSdkGlobal()
      .then(() => {
        if (!activo) return;
        setMp(new window.MercadoPago(import.meta.env.VITE_MP_PUBLIC_KEY, { locale: "es-PE" }));
      })
      .catch((err) =>
        activo &&
        setError(
          getErrorMessage(
            err,
            "No se pudo cargar el sistema de pago. Actualiza la página o inténtalo nuevamente."
          )
        )
      );
    return () => {
      activo = false;
    };
  }, []);

  return { mp, error };
}
