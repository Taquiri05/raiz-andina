import { create } from "zustand";
import { persist } from "zustand/middleware";

/**
 * Sede elegida por el cliente/invitado (RF-MEN-00, RN-01): la carta, el
 * carrito y los tiempos de entrega dependen de ella. Se persiste para que
 * no haya que re-elegir en cada visita; los Pasos 9+ (carta, carrito) leen
 * `sedeId` de acá.
 */
export const useSedeStore = create(
  persist(
    (set) => ({
      sedeId: null,
      sede: null,

      elegirSede: (sede) => set({ sedeId: sede.id, sede }),

      limpiarSede: () => set({ sedeId: null, sede: null }),
    }),
    { name: "sede-storage" }
  )
);
