const PARTICULAS = new Set(["de", "del", "la", "las", "los", "y", "e", "van", "von"]);

const capitalizar = (palabra) => palabra.charAt(0).toLocaleUpperCase("es") + palabra.slice(1);

/**
 * Presentación de nombres de personas: «JHONATAN CONDE TAQUIRI» -> «Jhonatan Conde Taquiri».
 * Solo corrige nombres escritos todo en mayúsculas o todo en minúsculas; los que ya traen mayúsculas y minúsculas
 * mezcladas («María de los Ángeles», «Cliente E2E») se muestran tal cual. No cambia el dato guardado.
 */
export function formatearNombre(nombre) {
  const texto = String(nombre ?? "").trim().replace(/\s+/g, " ");
  if (!texto) return "";
  const minusculas = texto.toLocaleLowerCase("es");
  if (texto !== texto.toLocaleUpperCase("es") && texto !== minusculas) return texto;
  return minusculas
    .split(" ")
    .map((palabra, i) => (i > 0 && PARTICULAS.has(palabra) ? palabra : palabra.split("-").map(capitalizar).join("-")))
    .join(" ");
}
