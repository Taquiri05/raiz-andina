const prefijo = "raiz-andina:checkout:";

// Solo se guarda una huella y la clave aleatoria, nunca el contenido del carrito ni los datos del invitado.
export async function claveCheckout(datos, usuarioId) {
  const bytes = new TextEncoder().encode(JSON.stringify([usuarioId, datos]));
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  const huella = Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
  const ubicacion = prefijo + huella;
  const recuperar = () => {
    let clave = localStorage.getItem(ubicacion);
    if (!clave) {
      clave = crypto.randomUUID();
      localStorage.setItem(ubicacion, clave);
    }
    return {
      clave,
      limpiar: () => {
        if (localStorage.getItem(ubicacion) === clave) localStorage.removeItem(ubicacion);
      },
    };
  };
  return navigator.locks ? navigator.locks.request(ubicacion, recuperar) : recuperar();
}
