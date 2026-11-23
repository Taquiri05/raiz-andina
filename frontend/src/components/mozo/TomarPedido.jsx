import { useEffect, useMemo, useState } from "react";
import { Minus, Plus } from "lucide-react";
import { cartaService } from "@/services/cartaService";
import { getErrorMessage } from "@/services/api";
import { formatearPrecio } from "@/utils/formatters";
import { Button } from "@/components/ui/Button";
import { Alert, EmptyState, Spinner } from "@/components/ui/Spinner";

/** Carta de la sede para tomar un pedido por ronda (RF-MES-03). Los precios los fija el servidor. */
export function TomarPedido({ sedeId, onConfirmar, onCancelar, enviando }) {
  const [platillos, setPlatillos] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");
  const [cantidades, setCantidades] = useState({});

  useEffect(() => {
    let activo = true;
    cartaService
      .getPlatillos({ sede_id: sedeId, activo: true })
      .then((datos) => activo && setPlatillos(datos.filter((p) => p.disponible !== false)))
      .catch((err) => activo && setError(getErrorMessage(err)))
      .finally(() => activo && setCargando(false));
    return () => {
      activo = false;
    };
  }, [sedeId]);

  const seleccion = useMemo(
    () => platillos.filter((p) => cantidades[p.id] > 0),
    [platillos, cantidades]
  );
  const total = seleccion.reduce((suma, p) => suma + p.precio * cantidades[p.id], 0);
  const cambiar = (id, delta) =>
    setCantidades((actual) => ({ ...actual, [id]: Math.max(0, Math.min(50, (actual[id] || 0) + delta)) }));

  if (cargando) return <div className="flex justify-center py-8"><Spinner label="Cargando la carta" /></div>;
  if (error) return <Alert variant="error">{error}</Alert>;
  if (platillos.length === 0) {
    return (
      <EmptyState title="No hay platos disponibles" description="La carta de esta sede no tiene platos disponibles ahora." />
    );
  }

  return (
    <section aria-labelledby="titulo-nuevo-pedido" className="space-y-3">
      <h3 id="titulo-nuevo-pedido" className="font-display text-2xl font-extrabold text-brand-ink">Nuevo pedido</h3>
      <ul className="max-h-[50vh] divide-y divide-brand-line overflow-y-auto rounded-xl border border-brand-line bg-brand-surface">
        {platillos.map((p) => (
          <li key={p.id} data-platillo={p.nombre} className="flex items-center justify-between gap-3 p-3">
            <div className="min-w-0">
              <p className="truncate text-base font-bold text-brand-ink">{p.nombre}</p>
              <p className="text-base font-semibold text-brand-orange">{formatearPrecio(p.precio)}</p>
            </div>
            <div className="flex shrink-0 items-center gap-1">
              <Button variant="outline" size="icon" className="h-11 w-11 border-2" aria-label={`Quitar ${p.nombre}`} onClick={() => cambiar(p.id, -1)} disabled={!cantidades[p.id]}>
                <Minus className="h-4 w-4" />
              </Button>
              <span className="w-9 text-center text-lg font-bold tabular-nums" aria-live="polite">{cantidades[p.id] || 0}</span>
              <Button variant="outline" size="icon" className="h-11 w-11 border-2" aria-label={`Agregar ${p.nombre}`} onClick={() => cambiar(p.id, 1)}>
                <Plus className="h-4 w-4" />
              </Button>
            </div>
          </li>
        ))}
      </ul>
      <p className="text-right font-display text-xl font-extrabold text-brand-ink">Total del pedido: <span className="tabular-nums text-brand-orange">{formatearPrecio(total)}</span></p>
      <div className="flex flex-wrap justify-end gap-2">
        <Button variant="ghost" className="min-h-12 text-base" onClick={onCancelar} disabled={enviando}>Volver</Button>
        <Button
          variant="orange"
          className="min-h-12 px-6 text-base font-bold"
          disabled={enviando || seleccion.length === 0}
          onClick={() => onConfirmar(seleccion.map((p) => ({ producto_id: p.id, cantidad: cantidades[p.id] })))}
        >
          {enviando ? "Guardando…" : "Guardar pedido"}
        </Button>
      </div>
    </section>
  );
}
