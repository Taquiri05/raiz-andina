const PREFIJO = "raiz-andina:reserva:";

const clave = (codigo) => `${PREFIJO}${codigo}`;

function seguro(accion) {
  try {
    return accion();
  } catch {
    // Navegación privada o almacenamiento bloqueado: la página sigue funcionando sin él.
    return null;
  }
}

/** Conserva localmente el secreto que el invitado recibe una sola vez al reservar. */
export function guardarTokenReserva(codigo, token) {
  if (codigo && token) seguro(() => localStorage.setItem(clave(codigo), token));
}

export function obtenerTokenReserva(codigo) {
  return codigo ? seguro(() => localStorage.getItem(clave(codigo))) : null;
}

/** Una reserva terminada (cancelada o completada) ya no necesita conservar su acceso. */
export function eliminarTokenReserva(codigo) {
  if (codigo) seguro(() => localStorage.removeItem(clave(codigo)));
}
