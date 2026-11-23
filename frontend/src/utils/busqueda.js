/**
 * Búsqueda y filtros de la carta (HU-12, RF-MEN-06). Funciones puras y probables: la carta de la sede ya está cargada
 * en el navegador, así que se filtra en el CLIENTE, sin recargar ni volver a llamar al servidor.
 */

/** Minúsculas, sin tildes ni diéresis y con los espacios compactados: «Tallarín» y «  TALLARIN » coinciden. */
export function normalizarTexto(valor) {
  return String(valor ?? "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/\s+/g, " ")
    .trim();
}

export const FILTROS_VACIOS = {
  texto: "",
  categoriaId: "",
  precioMin: "",
  precioMax: "",
  etiqueta: "",
  soloFavoritos: false,
};

/** ¿Hay algún filtro activo? (el recomendado del día y los títulos se ocultan mientras se filtra). */
export function hayFiltrosActivos(filtros) {
  return Boolean(
    normalizarTexto(filtros.texto) ||
      filtros.categoriaId ||
      filtros.precioMin !== "" ||
      filtros.precioMax !== "" ||
      filtros.etiqueta ||
      filtros.soloFavoritos
  );
}

/**
 * ¿Algún campo del formulario tiene algo escrito o elegido? A diferencia de `hayFiltrosActivos`, cuenta el texto
 * tal cual (también solo espacios): si el campo se ve con contenido, «Limpiar filtros» debe poder vaciarlo.
 */
export function hayValoresEnFiltros(filtros) {
  return (
    hayFiltrosActivos(filtros) ||
    Boolean(filtros.texto) ||
    Boolean(filtros.precioMin) ||
    Boolean(filtros.precioMax)
  );
}

function numeroOnulo(valor) {
  if (valor === "" || valor === null || valor === undefined) return null;
  const n = Number(String(valor).replace(",", "."));
  return Number.isFinite(n) ? n : null;
}

/** ¿Cumple el platillo TODOS los filtros a la vez? (CA2). El agotado no se excluye: se muestra atenuado. */
export function cumpleFiltros(platillo, categoria, filtros, favoritos) {
  const texto = normalizarTexto(filtros.texto);
  if (texto && !normalizarTexto(platillo.nombre).includes(texto)) return false;
  if (filtros.categoriaId && String(categoria.id) !== String(filtros.categoriaId)) return false;
  const min = numeroOnulo(filtros.precioMin);
  const max = numeroOnulo(filtros.precioMax);
  if (min !== null && platillo.precio < min) return false;
  if (max !== null && platillo.precio > max) return false;
  if (filtros.etiqueta && !(platillo.etiquetas || []).includes(filtros.etiqueta)) return false;
  if (filtros.soloFavoritos && !favoritos?.has(platillo.id)) return false;
  return true;
}

/** Devuelve las categorías con solo los platillos que cumplen los filtros, sin las categorías que queden vacías. */
export function filtrarCarta(categorias, filtros, favoritos = new Set()) {
  return categorias
    .map((categoria) => ({
      ...categoria,
      platillos: (categoria.platillos || []).filter((p) => cumpleFiltros(p, categoria, filtros, favoritos)),
    }))
    .filter((categoria) => categoria.platillos.length > 0);
}

export function contarPlatillos(categorias) {
  return categorias.reduce((total, categoria) => total + (categoria.platillos?.length || 0), 0);
}
