/** Guarda un archivo recibido de la API (Blob) con el nombre indicado. */
export function descargarArchivo(blob, nombre) {
  const url = URL.createObjectURL(blob);
  const enlace = document.createElement("a");
  enlace.href = url;
  enlace.download = nombre;
  document.body.appendChild(enlace);
  enlace.click();
  enlace.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** El servidor responde JSON con el motivo aunque se haya pedido un Blob (p. ej. «el periodo no puede superar 366 días»). */
export async function mensajeDeErrorBlob(error, respaldo) {
  try {
    const texto = await error?.response?.data?.text?.();
    return texto ? JSON.parse(texto).error || respaldo : respaldo;
  } catch {
    return respaldo;
  }
}
