// Etiquetas de tipo de movimiento: colores propios con contraste AA verificado por `npm run contraste`.
// Entrada verde, salida por venta terracota, ajuste ámbar y reversión azul; el texto siempre dice el tipo (no solo el color).
export const TIPOS_MOVIMIENTO = {
  ENTRADA: { etiqueta: "Entrada", texto: "#1B5640", fondo: "#DCEBDD", borde: "#236B52" },
  SALIDA_VENTA: { etiqueta: "Salida por venta", texto: "#7E3B17", fondo: "#F1D6C0", borde: "#9C4A1E" },
  AJUSTE: { etiqueta: "Ajuste", texto: "#5B3A00", fondo: "#F5DDA0", borde: "#8A5A00" },
  REVERSION: { etiqueta: "Reversión", texto: "#1F4668", fondo: "#DCE7F1", borde: "#2F6290" },
};

export const estiloTipo = (tipo) => {
  const t = TIPOS_MOVIMIENTO[tipo];
  return t ? { color: t.texto, backgroundColor: t.fondo, borderColor: t.borde } : {};
};
