const PREFIJO = "raiz-andina:seguimiento:";

const clave = (codigo) => `${PREFIJO}${codigo}`;

/** Conserva localmente el secreto entregado una sola vez al invitado. */
export function guardarTokenSeguimiento(codigo, token) {
  if (codigo && token) localStorage.setItem(clave(codigo), token);
}

export function obtenerTokenSeguimiento(codigo) {
  return codigo ? localStorage.getItem(clave(codigo)) : null;
}

/** Un pedido finalizado ya no necesita conservar su capacidad de seguimiento. */
export function eliminarTokenSeguimiento(codigo) {
  if (codigo) localStorage.removeItem(clave(codigo));
}
