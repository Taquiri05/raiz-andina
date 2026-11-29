import { useEffect, useMemo, useState } from "react";
import { ArrowLeft, Minus, Plus, Save } from "lucide-react";
import { cartaService } from "@/services/cartaService";
import { getErrorMessage } from "@/services/api";
import { formatearPrecio } from "@/utils/formatters";
import { Button } from "@/components/ui/Button";
import { Alert, EmptyState, Spinner } from "@/components/ui/Spinner";

const MAXIMO_POR_PLATO = 50;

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
    setCantidades((actual) => ({ ...actual, [id]: Math.max(0, Math.min(MAXIMO_POR_PLATO, (actual[id] || 0) + delta)) }));

  if (cargando) return <div className="flex justify-center py-8"><Spinner label="Cargando la carta" /></div>;
  return (
    <section aria-labelledby="titulo-nuevo-pedido" className="space-y-3">
      <h3 id="titulo-nuevo-pedido" className="font-display text-2xl font-extrabold text-brand-ink">Nuevo pedido</h3>
      {error ? <Alert variant="error">{error}</Alert> : platillos.length === 0 ? (
        <EmptyState title="No hay platos disponibles" description="La carta de esta sede no tiene platos disponibles ahora." />
      ) : (
        <>
          <ul className="max-h-[50dvh] divide-y divide-brand-line overflow-y-auto rounded-xl border border-brand-line bg-brand-surface">
            {platillos.map((p) => (
              <li key={p.id} data-platillo={p.nombre} className="flex flex-wrap items-center justify-between gap-2 p-3">
                <div className="min-w-0">
                  <p className="break-words text-base font-bold text-brand-ink">{p.nombre}</p>
                  <p className="text-base font-semibold text-brand-orange">{formatearPrecio(p.precio)}</p>
                </div>
                <div className="flex shrink-0 items-center gap-1">
                  <Button variant="outline" size="icon" className="mozo-secundario" aria-label={`Quitar ${p.nombre}`} onClick={() => cambiar(p.id, -1)} disabled={enviando || !cantidades[p.id]}>
                    <Minus className="h-4 w-4" aria-hidden="true" />
                  </Button>
                  <span className="w-9 text-center text-lg font-bold tabular-nums" aria-live="polite">{cantidades[p.id] || 0}</span>
                  <Button size="icon" className="mozo-positivo" aria-label={`Agregar ${p.nombre}`} onClick={() => cambiar(p.id, 1)} disabled={enviando || cantidades[p.id] >= MAXIMO_POR_PLATO}>
                    <Plus className="h-4 w-4" aria-hidden="true" />
                  </Button>
                </div>
              </li>
            ))}
          </ul>
          <p className="mozo-panel-total text-right font-display text-xl font-extrabold text-brand-ink">
            Total del pedido: <span className="tabular-nums text-brand-orange">{formatearPrecio(total)}</span>
          </p>
        </>
      )}
      <div className="flex flex-col gap-2 sm:flex-row sm:justify-end">
        <Button variant="outline" className="mozo-secundario text-base" onClick={onCancelar} disabled={enviando}>
          <ArrowLeft className="h-4 w-4" aria-hidden="true" /> Volver
        </Button>
        {!error && platillos.length > 0 && (
          <Button
            className="mozo-primario px-6 text-base"
            disabled={enviando || seleccion.length === 0}
            onClick={() => onConfirmar(seleccion.map((p) => ({ producto_id: p.id, cantidad: cantidades[p.id] })))}
          >
            <Save className="h-4 w-4" aria-hidden="true" /> {enviando ? "Guardando…" : "Guardar pedido"}
          </Button>
        )}
      </div>
    </section>
  );
}
