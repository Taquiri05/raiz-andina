import { resumenPuntos } from "@/utils/puntosFidelizacion";
import { useCallback, useEffect, useState } from "react";
import { Gift, History, Star, Ticket } from "lucide-react";
import { fidelizacionService } from "@/services/fidelizacionService";
import { getErrorMessage } from "@/services/api";
import { useFidelizacionStore } from "@/store/fidelizacionStore";
import { formatearPrecio } from "@/utils/formatters";
import { formatearFechaLima } from "@/utils/fechaHora";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Alert, EmptyState, Spinner } from "@/components/ui/Spinner";

const VARIANTE_NIVEL = { BRONCE: "warning", PLATA: "info", ORO: "success" };
const ETIQUETA_TIPO = { GANADO: "Ganados", CANJEADO: "Canjeados", REVERTIDO: "Revertidos", AJUSTE: "Ajuste" };
const VARIANTE_CUPON = { DISPONIBLE: "success", USADO: "default", VENCIDO: "danger" };
const ETIQUETA_CUPON = { DISPONIBLE: "Disponible", USADO: "Usado", VENCIDO: "Vencido" };

function fecha(iso) {
  if (!iso) return "";
  return formatearFechaLima(iso);
}

function descripcionDescuento(item) {
  return item.tipo_descuento === "PORCENTAJE"
    ? `${item.valor}% de descuento`
    : `${formatearPrecio(item.valor)} de descuento`;
}

const TITULO_SECCION = "font-display text-2xl font-extrabold text-brand-ink sm:text-3xl";
const TITULO_BLOQUE = "flex items-center gap-2 font-display text-xl font-extrabold text-brand-ink";

function capitalizar(nivel) {
  return nivel ? nivel.charAt(0) + nivel.slice(1).toLowerCase() : "";
}

function BarraProgreso({ cuenta }) {
  const { hayBarra, umbral: total, porcentaje, acumulados } = resumenPuntos(cuenta);
  if (!hayBarra) {
    return <p className="text-base font-medium text-brand-ink">Estás en el nivel más alto. ¡Gracias por tu preferencia!</p>;
  }
  const siguiente = capitalizar(cuenta.siguiente_nivel);
  return (
    <div>
      <div className="mb-2 flex items-baseline justify-between gap-3 text-sm font-semibold text-brand-ink">
        <span>Nivel {cuenta.nivel_etiqueta}</span>
        <span>Nivel {siguiente}</span>
      </div>
      <div
        role="progressbar"
        aria-label={`Avance hacia el nivel ${cuenta.siguiente_nivel}`}
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={Math.min(acumulados, total)}
        className="h-4 w-full overflow-hidden rounded-full border border-brand-line bg-brand-cream"
      >
        <div className="h-full rounded-full bg-brand-orange transition-[width] duration-300" style={{ width: `${porcentaje}%` }} />
      </div>
      <p className="mt-2 text-base text-brand-ink">
        Te faltan <strong>{cuenta.puntos_faltantes}</strong> puntos acumulados para el nivel {siguiente}.
      </p>
    </div>
  );
}

/** Sección "Mis puntos" de Mi cuenta (HU-41 CA2, HU-42): saldo, nivel, canje, cupones e historial. */
export function PuntosFidelizacion({ onCuenta }) {
  const version = useFidelizacionStore((s) => s.version);
  const [cuenta, setCuenta] = useState(null);
  const [catalogo, setCatalogo] = useState([]);
  const [cupones, setCupones] = useState([]);
  const [historial, setHistorial] = useState({ items: [], pagina: 1, paginas: 1, total: 0 });
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");
  const [canjeando, setCanjeando] = useState(null);
  const [exito, setExito] = useState("");

  const cargar = useCallback(async () => {
    try {
      const [c, cat, cup, mov] = await Promise.all([
        fidelizacionService.miCuenta(),
        fidelizacionService.catalogo(),
        fidelizacionService.cupones(),
        fidelizacionService.movimientos(1, 5),
      ]);
      setCuenta(c);
      onCuenta?.(c);
      setCatalogo(cat);
      setCupones(cup);
      setHistorial(mov);
      setError("");
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setCargando(false);
    }
  }, [onCuenta]);

  useEffect(() => {
    cargar();
  }, [cargar, version]);

  const canjear = async (item) => {
    setCanjeando(item.id);
    setError("");
    setExito("");
    try {
      const resultado = await fidelizacionService.canjear(item.id);
      await cargar();
      setExito(`Canjeaste «${item.nombre}». Tu código es ${resultado.cupon.codigo}.`);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setCanjeando(null);
    }
  };

  const verMas = async () => {
    try {
      const siguiente = await fidelizacionService.movimientos(historial.pagina + 1, 5);
      setHistorial((h) => ({ ...siguiente, items: [...h.items, ...siguiente.items] }));
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  if (cargando) {
    return (
      <div className="flex justify-center py-8" data-seccion="puntos">
        <Spinner label="Cargando tus puntos" />
      </div>
    );
  }

  return (
    <section aria-labelledby="puntos-title" className="space-y-6" data-seccion="puntos">
      <div className="flex items-center gap-2">
        <Star className="h-6 w-6 text-brand-orange" aria-hidden="true" />
        <h2 id="puntos-title" className={TITULO_SECCION}>Mis puntos</h2>
      </div>

      {error && (
        <Alert variant="error">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>{error}</span>
            <Button size="sm" variant="outline" onClick={cargar}>Reintentar</Button>
          </div>
        </Alert>
      )}
      {exito && <Alert variant="success">{exito}</Alert>}

      {cuenta && (
        <Card>
          <CardContent className="space-y-5 p-5 sm:p-6">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div>
                <p className="text-sm font-semibold text-brand-muted">Saldo disponible</p>
                <p className="font-display text-5xl font-extrabold tabular-nums text-brand-ink" data-saldo-puntos>
                  {resumenPuntos(cuenta).saldo} <span className="text-xl font-bold text-brand-muted">puntos</span>
                </p>
              </div>
              <div className="sm:text-right">
                <Badge variant={VARIANTE_NIVEL[cuenta.nivel]} data-nivel={cuenta.nivel} className="px-3 py-1.5 text-sm">Nivel {cuenta.nivel_etiqueta}</Badge>
                <p className="mt-2 text-sm font-medium text-brand-muted">Tus puntos se multiplican ×{cuenta.multiplicador}</p>
              </div>
            </div>
            <div>
              <p className="text-sm font-semibold text-brand-muted">Puntos acumulados en los últimos 12 meses</p>
              <p className="text-2xl font-bold tabular-nums text-brand-ink" data-puntos-acumulados>
                {resumenPuntos(cuenta).acumulados} <span className="text-base font-semibold text-brand-muted">puntos</span>
              </p>
            </div>
            <BarraProgreso cuenta={cuenta} />
            <p className="border-t border-brand-line pt-4 text-sm text-brand-muted">
              Acumulas puntos con cada pedido que recibes. El nivel se calcula con los puntos acumulados de los últimos
              12 meses; canjear puntos no baja tu nivel.
            </p>
          </CardContent>
        </Card>
      )}

      <div className="space-y-3">
        <h3 className={TITULO_BLOQUE}><Gift className="h-5 w-5 text-brand-orange" aria-hidden="true" /> Canjear puntos</h3>
        {catalogo.length === 0 ? (
          <p className="text-base text-brand-muted">Por ahora no hay cupones para canjear.</p>
        ) : (
          <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {catalogo.map((item) => (
              <li key={item.id} data-catalogo-item={item.nombre}>
                <Card className="h-full">
                  <CardContent className="flex h-full flex-col gap-2 p-5">
                    <p className="font-display text-lg font-extrabold leading-tight text-brand-ink">{item.nombre}</p>
                    <p className="text-sm font-medium text-brand-ink">{descripcionDescuento(item)}</p>
                    <p className="font-display text-2xl font-extrabold tabular-nums text-brand-orange">{item.puntos_requeridos} <span className="text-base">puntos</span></p>
                    {item.monto_minimo_pedido > 0 && (
                      <p className="text-sm text-brand-muted">Pedido mínimo {formatearPrecio(item.monto_minimo_pedido)}</p>
                    )}
                    <p className="text-sm text-brand-muted">Vigencia: {item.vigencia_dias} días desde el canje</p>
                    {item.motivo && <p className="text-sm font-semibold text-brand-error">{item.motivo}</p>}
                    <Button className="mt-auto min-h-11 w-full" variant="orange" size="sm" disabled={!item.canjeable || canjeando === item.id}
                      onClick={() => canjear(item)}>
                      {canjeando === item.id ? "Canjeando…" : "Canjear"}
                    </Button>
                  </CardContent>
                </Card>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="space-y-3">
        <h3 className={TITULO_BLOQUE}><Ticket className="h-5 w-5 text-brand-orange" aria-hidden="true" /> Mis cupones</h3>
        {cupones.length === 0 ? (
          <EmptyState icon={Ticket} title="Aún no tienes cupones" description="Canjea tus puntos y úsalos al confirmar un pedido." />
        ) : (
          <ul className="space-y-2">
            {cupones.map((cupon) => (
              <li key={cupon.id} data-cupon={cupon.codigo}>
                <Card>
                  <CardContent className="flex flex-wrap items-center justify-between gap-3 p-4 sm:p-5">
                    <div className="min-w-0">
                      <p className="font-mono text-lg font-semibold tracking-wide text-brand-brick">{cupon.codigo}</p>
                      <p className="text-sm text-brand-ink">{cupon.nombre} · vence {fecha(cupon.vence_at)}</p>
                    </div>
                    <Badge variant={VARIANTE_CUPON[cupon.estado]} className={cupon.estado === "USADO" ? "border border-brand-line bg-brand-surface text-brand-ink" : ""}>{ETIQUETA_CUPON[cupon.estado]}</Badge>
                  </CardContent>
                </Card>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="space-y-3">
        <h3 className={TITULO_BLOQUE}><History className="h-5 w-5 text-brand-orange" aria-hidden="true" /> Historial de puntos</h3>
        {historial.items.length === 0 ? (
          <p className="text-sm text-brand-muted">Todavía no tienes movimientos. Tus puntos aparecerán aquí cuando recibas un pedido.</p>
        ) : (
          <>
            <ul className="divide-y divide-brand-line rounded-lg border border-brand-line bg-brand-surface">
              {historial.items.map((mov) => (
                <li key={mov.id} className="flex items-center justify-between gap-3 p-3 text-sm">
                  <span className="min-w-0">
                    <span className="block font-medium text-brand-brick">{ETIQUETA_TIPO[mov.tipo] || mov.tipo}</span>
                    <span className="block truncate text-brand-muted">{mov.descripcion || ""} · {fecha(mov.created_at)}</span>
                  </span>
                  <span className={mov.puntos >= 0 ? "font-semibold text-brand-success" : "font-semibold text-brand-error"}>
                    {mov.puntos > 0 ? "+" : ""}{mov.puntos}
                  </span>
                </li>
              ))}
            </ul>
            {historial.pagina < historial.paginas && (
              <Button variant="outline" size="sm" onClick={verMas}>Ver más movimientos</Button>
            )}
          </>
        )}
      </div>
    </section>
  );
}
