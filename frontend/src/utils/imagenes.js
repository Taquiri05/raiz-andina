const MARCA_CLOUDINARY = "/image/upload/";
// Solo peso y formato: el recorte (o no) lo decide el componente ImagenProducto, no Cloudinary.
const TRANSFORMACION = "f_auto,q_auto";

/**
 * Versión optimizada de una imagen de Cloudinary (formato y calidad automáticos, sin forzar recorte) con `src` de
 * `ancho` px y `srcSet` 1x/2x para pantallas densas; no usa c_fill: la foto conserva su proporción. Solo
 * cambia lo que se pide al navegador: la URL guardada en la base de datos no se toca. Una URL que no es de
 * Cloudinary (o que ya trae transformaciones) se devuelve tal cual.
 */
export function imagenResponsiva(url, ancho = 480) {
  if (typeof url !== "string") return { src: url, srcSet: undefined };
  let direccion;
  try {
    direccion = new URL(url);
  } catch {
    return { src: url, srcSet: undefined };
  }
  const indice = direccion.pathname.indexOf(MARCA_CLOUDINARY);
  if (direccion.hostname !== "res.cloudinary.com" || indice === -1) return { src: url, srcSet: undefined };
  const resto = direccion.pathname.slice(indice + MARCA_CLOUDINARY.length);
  // Si el primer tramo no es una versión (v123…) ni el id, ya hay transformaciones aplicadas: se respetan.
  if (/^[a-z]{1,3}_[^/]*\//.test(resto)) return { src: url, srcSet: undefined };
  const con = (w) => `${direccion.origin}${direccion.pathname.slice(0, indice)}${MARCA_CLOUDINARY}${TRANSFORMACION},w_${w}/${resto}${direccion.search}`;
  return { src: con(ancho), srcSet: `${con(ancho)} 1x, ${con(ancho * 2)} 2x` };
}
