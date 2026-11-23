import { create } from "zustand";
import { persist } from "zustand/middleware";

/**
 * Carrito del cliente para pedidos delivery/recojo (RF-PED-01, HU-18).
 * Distinto del `cartStore` heredado de /takeaway (otro flujo, otro backend
 * de creación de pedido) — nombres de campo propios (`productoId`, no
 * `platillo_id`) para no confundirlos.
 *
 * Guarda `sedeId` junto con los items: el backend rechaza un pedido con
 * productos de sedes distintas (RN-07), así que el carrito solo puede
 * pertenecer a una sede a la vez. `sincronizarSede` es lo que hace cumplir
 * eso cuando el cliente elige una sede distinta (ver SeleccionarSedePage).
 */
export const useCarritoStore = create(
  persist(
    (set, get) => ({
      sedeId: null,
      items: [], // { productoId, nombre, precio, imagenUrl, cantidad, nota }

      agregarItem: (producto, sedeId) => {
        if (!get().sedeId) set({ sedeId });

        const items = get().items;
        const existente = items.find((i) => i.productoId === producto.id);

        if (existente) {
          set({
            items: items.map((i) =>
              i.productoId === producto.id ? { ...i, cantidad: i.cantidad + 1 } : i
            ),
          });
        } else {
          set({
            items: [
              ...items,
              {
                productoId: producto.id,
                nombre: producto.nombre,
                precio: producto.precio,
                imagenUrl: producto.imagen_url,
                cantidad: 1,
                nota: "",
              },
            ],
          });
        }
      },

      quitarItem: (productoId) =>
        set({ items: get().items.filter((i) => i.productoId !== productoId) }),

      actualizarCantidad: (productoId, cantidad) => {
        if (cantidad <= 0) {
          get().quitarItem(productoId);
          return;
        }
        set({
          items: get().items.map((i) =>
            i.productoId === productoId ? { ...i, cantidad } : i
          ),
        });
      },

      actualizarNota: (productoId, nota) =>
        set({
          items: get().items.map((i) => (i.productoId === productoId ? { ...i, nota } : i)),
        }),

      vaciarCarrito: () => set({ items: [], sedeId: null }),

      /**
       * Se llama al elegir sede (RF-MEN-00). Si el carrito tenía productos
       * de una sede distinta, los descarta — evita que el cliente arme un
       * pedido mezclando sedes, que el backend rechazaría igual. Devuelve
       * `true` si vació algo, para que la pantalla pueda avisar.
       */
      sincronizarSede: (nuevoSedeId) => {
        const { sedeId, items } = get();
        const vacio = Boolean(sedeId && sedeId !== nuevoSedeId && items.length > 0);
        set(vacio ? { sedeId: nuevoSedeId, items: [] } : { sedeId: nuevoSedeId });
        return vacio;
      },

      /**
       * Reemplaza el carrito completo por las líneas de un pedido anterior (HU-23).
       * Fija la sede junto con los items en un solo paso: no pasa por `sincronizarSede`,
       * así que no dispara el aviso de "carrito vaciado por cambio de sede".
       * `lineas`: { producto_id, nombre, precio_actual, cantidad, nota, imagen_url }.
       */
      reemplazarCarrito: (nuevoSedeId, lineas) =>
        set({
          sedeId: nuevoSedeId,
          items: lineas.map((l) => ({
            productoId: l.producto_id,
            nombre: l.nombre,
            precio: l.precio_actual,
            imagenUrl: l.imagen_url || null,
            cantidad: l.cantidad,
            nota: l.nota || "",
          })),
        }),

      totalItems: () => get().items.reduce((sum, i) => sum + i.cantidad, 0),

      subtotal: () => get().items.reduce((sum, i) => sum + i.precio * i.cantidad, 0),

      /** Payload de `items` tal como lo espera POST /api/pedidos. */
      itemsParaPedido: () =>
        get().items.map(({ productoId, cantidad, nota }) => ({
          producto_id: productoId,
          cantidad,
          ...(nota ? { nota } : {}),
        })),
    }),
    { name: "carrito-storage" }
  )
);
