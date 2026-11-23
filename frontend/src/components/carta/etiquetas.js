/** Etiquetas manuales de un producto (HU-13). Se muestran con TEXTO, no solo con color. */
export const ETIQUETAS_PRODUCTO = {
  MAS_VENDIDO: { label: "Más vendido", variant: "warning" },
  NUEVO: { label: "Nuevo", variant: "success" },
  PICANTE: { label: "Picante", variant: "danger" },
};

/** Solo estas dos etiquetas son editables; MAS_VENDIDO llega calculada por D1. */
export const ORDEN_ETIQUETAS = ["NUEVO", "PICANTE"];
