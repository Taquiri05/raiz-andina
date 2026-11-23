import { create } from "zustand";

/**
 * Eventos de Fidelización recibidos en vivo. `version` sube con cada cambio de
 * puntos para que "Mi cuenta" recargue; `aviso` es el mensaje de nivel pendiente
 * de leer. No se persiste: el estado real siempre se vuelve a pedir al servidor.
 */
export const useFidelizacionStore = create((set) => ({
  aviso: null,
  version: 0,
  registrarCambio: () => set((s) => ({ version: s.version + 1 })),
  avisarNivel: (aviso) => set((s) => ({ aviso, version: s.version + 1 })),
  descartarAviso: () => set({ aviso: null }),
}));
