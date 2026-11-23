import { useCallback, useEffect, useRef, useState } from "react";
import { cartaService } from "@/services/cartaService";
import { getErrorMessage } from "@/services/api";
import { useAuthStore } from "@/store/authStore";

/**
 * Favoritos (HU-15) y calificaciones (HU-16) del cliente en la sede activa. Solo existen para el CLIENTE con sesión:
 * un invitado o el personal no los ven (`esCliente = false`). Son por usuario, por eso NO viajan en la carta cacheada.
 */
export function useOpinionesCarta(sedeId, alCambiarCarta) {
  const esCliente = useAuthStore((s) => s.isAuthenticated && s.usuario?.rol === "CLIENTE");
  const [favoritos, setFavoritos] = useState(new Set());
  const [calificables, setCalificables] = useState(new Set());
  const [mias, setMias] = useState({});
  const [aviso, setAviso] = useState("");
  const versionFavoritos = useRef(0);

  useEffect(() => {
    if (!esCliente || !sedeId) {
      setFavoritos(new Set());
      setCalificables(new Set());
      setMias({});
      return;
    }
    const versionCarga = ++versionFavoritos.current;
    cartaService
      .getFavoritos(sedeId)
      .then((lista) => {
        if (versionCarga === versionFavoritos.current) {
          setFavoritos(new Set(lista.map((p) => p.id)));
        }
      })
      .catch(() => {});
    cartaService
      .getMisCalificaciones(sedeId)
      .then((r) => {
        setCalificables(new Set(r.calificables));
        setMias(r.mias);
      })
      .catch(() => {});
  }, [esCliente, sedeId]);

  const alternarFavorito = useCallback(
    async (productoId) => {
      const eraFavorito = favoritos.has(productoId);
      versionFavoritos.current += 1;
      setFavoritos((prev) => {
        const copia = new Set(prev);
        if (eraFavorito) copia.delete(productoId);
        else copia.add(productoId);
        return copia;
      });
      try {
        await (eraFavorito ? cartaService.quitarFavorito(productoId) : cartaService.marcarFavorito(productoId));
        setAviso("");
      } catch (err) {
        setFavoritos((prev) => {
          const copia = new Set(prev);
          if (eraFavorito) copia.add(productoId);
          else copia.delete(productoId);
          return copia;
        });
        setAviso(getErrorMessage(err));
      }
    },
    [favoritos, versionFavoritos]
  );

  const calificar = useCallback(
    async (productoId, estrellas) => {
      try {
        const r = await cartaService.calificarPlatillo(productoId, estrellas);
        setMias((prev) => ({ ...prev, [String(productoId)]: r.estrellas }));
        setAviso("");
        alCambiarCarta?.(productoId, r);
      } catch (err) {
        setAviso(getErrorMessage(err));
      }
    },
    [alCambiarCarta]
  );

  return { esCliente, favoritos, calificables, mias, aviso, alternarFavorito, calificar };
}
