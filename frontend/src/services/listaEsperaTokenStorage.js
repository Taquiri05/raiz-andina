const PREFIJO = "raiz-andina:lista-espera:";

const clave = (id) => `${PREFIJO}${id}`;

function seguro(accion) {
  try {
    return accion();
  } catch {
    // Navegación privada o almacenamiento bloqueado: la página sigue funcionando sin él.
    return null;
  }
}

/**
 * Conserva localmente el secreto que el invitado recibe una sola vez al anotarse.
 * Limitación conocida: sin correo, si borra los datos del navegador pierde el acceso a su entrada.
 */
export function guardarTokenListaEspera(id, token) {
  if (id && token) seguro(() => localStorage.setItem(clave(id), token));
}

export function obtenerTokenListaEspera(id) {
  return id ? seguro(() => localStorage.getItem(clave(id))) : null;
}

/** Una entrada terminada (convertida, expirada o cancelada) ya no necesita conservar su acceso. */
export function eliminarTokenListaEspera(id) {
  if (id) seguro(() => localStorage.removeItem(clave(id)));
}
