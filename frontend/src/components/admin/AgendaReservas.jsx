import { useCallback, useEffect, useMemo, useState } from "react";
import { CalendarClock, CalendarX, Clock, Phone, Search, Users, UtensilsCrossed } from "lucide-react";
import { salonService } from "@/services/salonService";
import { getErrorMessage } from "@/services/api";
import { formatearFechaLima, formatearHora12, nombreDiaSemana } from "@/utils/fechaHora";
import { hoyLima } from "@/utils/franjasReserva";
import { formatearNombre } from "@/utils/nombres";
import { formatearTelefono } from "@/utils/peru";
import { textoPersonas, textoTipoMesa } from "@/utils/resumenReserva";
import { Paginador } from "@/components/admin/Paginador";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Alert, EmptyState, LoadingPage } from "@/components/ui/Spinner";
import { cn } from "@/lib/utils";

const POR_PAGINA = 10;
const MOTIVO_OTRO_DIA = "Disponible el día de la reserva";

const ESTADO_RESERVA = {
  pendiente: { etiqueta: "Pendiente", variante: "warning" },
  confirmada: { etiqueta: "Confirmada", variante: "info" },
  asistio: { etiqueta: "Asistió", variante: "success" },
  completada: { etiqueta: "Completada", variante: "success" },
  cancelada: { etiqueta: "Cancelada", variante: "danger" },
};

const ATAJOS = [
  { id: "desde_hoy", etiqueta: "Desde hoy", vacio: "No hay reservas desde hoy en adelante." },
  { id: "hoy", etiqueta: "Hoy", vacio: "No hay reservas para hoy." },
  { id: "manana", etiqueta: "Mañana", vacio: "No hay reservas para mañana." },
  { id: "proximos7", etiqueta: "Próximos 7 días", vacio: "No hay reservas en los próximos 7 días." },
  { id: "anteriores", etiqueta: "Anteriores", vacio: "No hay reservas anteriores." },
  { id: "rango", etiqueta: "Rango de fechas", vacio: "No hay reservas en ese rango." },
];

const CAMPO = "min-h-11 text-base";

/** Suma días a una fecha civil «YYYY-MM-DD» sin pasar por la zona horaria del navegador. */
function sumarDias(fecha, dias) {
  const [a, m, d] = fecha.split("-").map(Number);
  const f = new Date(Date.UTC(a, m - 1, d + dias));
  return f.toISOString().slice(0, 10);
}

const capitalizar = (t) => t.charAt(0).toUpperCase() + t.slice(1);

/** Encabezado de cada día de la lista: «Hoy», «Mañana» o «Jueves 19/11/2026». */
function encabezadoDia(fecha, hoy) {
  const corta = formatearFechaLima(fecha);
  if (fecha === hoy) return { titulo: "Hoy", detalle: corta + " (" + nombreDiaSemana(fecha) + ")" };
  if (fecha === sumarDias(hoy, 1)) return { titulo: "Mañana", detalle: corta + " (" + nombreDiaSemana(fecha) + ")" };
  return { titulo: capitalizar(nombreDiaSemana(fecha)) + " " + corta, detalle: null };
}

function FilaReserva({ reserva, hoy, procesando, onAccion }) {
  const info = ESTADO_RESERVA[reserva.estado] || { etiqueta: reserva.estado, variante: "default" };
  const cancelada = reserva.estado === "cancelada";
  const esHoy = reserva.fecha === hoy;
  const activa = reserva.estado === "pendiente" || reserva.estado === "confirmada";
  const motivoId = "motivo-" + reserva.id;
  const personas = textoPersonas(reserva.num_personas);
  const tipo = textoTipoMesa(reserva.tipo_ocasion);
  const telefono = formatearTelefono(reserva.cliente_contacto);

  return (
    <li data-reserva-dia={reserva.codigo_confirmacion}>
      <Card className={cn("min-w-0", cancelada && "border-dashed bg-brand-cream shadow-none")}>
        <CardContent className="flex flex-col gap-4 p-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="min-w-0 space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className={cn("font-mono text-xl font-bold tracking-wide", cancelada ? "text-brand-muted" : "text-brand-ink")}>
                {reserva.codigo_confirmacion}
              </span>
              <Badge variant={info.variante}>{info.etiqueta}</Badge>
            </div>
            <p className={cn("text-lg font-semibold", cancelada ? "text-brand-muted" : "text-brand-ink")}>
              {formatearNombre(reserva.cliente_nombre)}
              {telefono && (
                <span className="ml-3 inline-flex items-center gap-1.5 text-base font-medium text-brand-muted">
                  <Phone className="h-4 w-4" aria-hidden="true" />
                  {telefono}
                </span>
              )}
            </p>
            <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-base font-medium text-brand-muted">
              <span className="inline-flex items-center gap-1.5">
                <Clock className="h-4 w-4" aria-hidden="true" />
                {formatearFechaLima(reserva.fecha)} · {formatearHora12(reserva.hora)}
              </span>
              {personas && (
                <span className="inline-flex items-center gap-1.5">
                  <Users className="h-4 w-4" aria-hidden="true" />
                  {personas}
                </span>
              )}
              {reserva.mesa?.numero != null && (
                <span className="inline-flex items-center gap-1.5">
                  <UtensilsCrossed className="h-4 w-4" aria-hidden="true" />
                  Mesa {reserva.mesa.numero}
                  {tipo ? " · " + tipo : ""}
                </span>
              )}
            </p>
          </div>

          {activa && (
            <div className="flex shrink-0 flex-col gap-2 lg:items-end">
              <div className="flex flex-wrap items-center gap-2">
                {reserva.estado === "pendiente" && (
                  <Button size="sm" variant="outline" className="min-h-11 border-2" disabled={procesando}
                    onClick={() => onAccion(() => salonService.confirmarReserva(reserva.id), "Reserva confirmada.")}>
                    Confirmar
                  </Button>
                )}
                {reserva.estado === "confirmada" && (
                  <Button size="sm" variant="orange" className="min-h-11" disabled={procesando || !esHoy}
                    aria-describedby={!esHoy ? motivoId : undefined}
                    onClick={() => onAccion(() => salonService.marcarAsistio(reserva.id), "Llegada registrada: la mesa quedó ocupada.")}>
                    Asistió
                  </Button>
                )}
                <Button size="sm" variant="ghost" className="min-h-11 text-brand-muted underline underline-offset-4" disabled={procesando || !esHoy}
                  aria-describedby={!esHoy ? motivoId : undefined}
                  onClick={() => onAccion(() => salonService.marcarNoShow(reserva.id), "Reserva marcada como No-show.")}>
                  No se presentó
                </Button>
              </div>
              {!esHoy && (
                <p id={motivoId} className="text-sm font-medium text-brand-muted">
                  {MOTIVO_OTRO_DIA}
                </p>
              )}
            </div>
          )}
        </CardContent>
      </Card>
    </li>
  );
}

/**
 * Agenda de reservas de la sede de cualquier día (RF-RES-08). El orden (fecha y hora ascendente, canceladas al final de su
 * día; «Anteriores» la más reciente primero) y la paginación los hace el servidor. `version` fuerza una recarga tras una acción.
 */
export function AgendaReservas({ version, procesando, onAccion }) {
  const [atajo, setAtajo] = useState("desde_hoy");
  const [desde, setDesde] = useState("");
  const [hasta, setHasta] = useState("");
  const [estado, setEstado] = useState("");
  const [texto, setTexto] = useState("");
  const [busqueda, setBusqueda] = useState("");
  const [pagina, setPagina] = useState(1);
  const [datos, setDatos] = useState(null);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");
  const hoy = hoyLima();

  // El buscador no consulta en cada tecla: espera a que la persona deje de escribir.
  useEffect(() => {
    const id = window.setTimeout(() => {
      setBusqueda(texto.trim());
      setPagina(1);
    }, 350);
    return () => window.clearTimeout(id);
  }, [texto]);

  const parametros = useMemo(() => {
    const p = { page: pagina, page_size: POR_PAGINA };
    if (atajo === "hoy") Object.assign(p, { desde: hoy, hasta: hoy });
    if (atajo === "manana") Object.assign(p, { desde: sumarDias(hoy, 1), hasta: sumarDias(hoy, 1) });
    if (atajo === "proximos7") Object.assign(p, { desde: hoy, hasta: sumarDias(hoy, 6) });
    if (atajo === "anteriores") p.anteriores = 1;
    if (atajo === "rango") {
      if (desde) p.desde = desde;
      if (hasta) p.hasta = hasta;
    }
    if (estado) p.estado = estado;
    if (busqueda) p.q = busqueda;
    return p;
  }, [atajo, desde, hasta, estado, busqueda, pagina, hoy]);

  const cargar = useCallback(async () => {
    setCargando(true);
    try {
      setDatos(await salonService.listarAgenda(parametros));
      setError("");
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setCargando(false);
    }
  }, [parametros]);

  useEffect(() => {
    cargar();
  }, [cargar, version]);

  const cambiar = (fn) => (valor) => {
    fn(valor);
    setPagina(1);
  };

  const grupos = useMemo(() => {
    const lista = [];
    for (const r of datos?.items || []) {
      const ultimo = lista[lista.length - 1];
      if (ultimo && ultimo.fecha === r.fecha) ultimo.reservas.push(r);
      else lista.push({ fecha: r.fecha, reservas: [r] });
    }
    return lista;
  }, [datos]);

  const vacio = ATAJOS.find((a) => a.id === atajo)?.vacio || "No hay reservas.";
  const hayFiltros = Boolean(estado || busqueda);

  return (
    <section aria-labelledby="reservas-titulo" className="space-y-5">
      <h3 id="reservas-titulo" className="flex items-center gap-2 font-display text-2xl font-extrabold text-brand-ink">
        <CalendarClock className="h-6 w-6 text-brand-orange" aria-hidden="true" /> Reservas
      </h3>

      <div className="space-y-4 rounded-xl border border-brand-line bg-brand-surface p-4 shadow-card">
        <div role="group" aria-label="Rango de fechas" className="flex flex-wrap gap-2">
          {ATAJOS.map((a) => (
            <button
              key={a.id}
              type="button"
              aria-pressed={atajo === a.id}
              onClick={() => cambiar(setAtajo)(a.id)}
              className={cn(
                "min-h-11 rounded-full border-2 px-4 text-base font-bold transition-colors focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold",
                atajo === a.id ? "border-brand-brick bg-brand-brick text-brand-surface" : "border-brand-line bg-brand-surface text-brand-ink hover:border-brand-brick"
              )}
            >
              {a.etiqueta}
            </button>
          ))}
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {atajo === "rango" && (
            <>
              <label className="block text-base font-semibold text-brand-ink">
                Desde
                <Input type="date" className={CAMPO} value={desde} max={hasta || undefined} onChange={(e) => cambiar(setDesde)(e.target.value)} />
              </label>
              <label className="block text-base font-semibold text-brand-ink">
                Hasta
                <Input type="date" className={CAMPO} value={hasta} min={desde || undefined} onChange={(e) => cambiar(setHasta)(e.target.value)} />
              </label>
            </>
          )}
          <label className="block text-base font-semibold text-brand-ink">
            Estado
            <Select className={CAMPO} value={estado} onChange={(e) => cambiar(setEstado)(e.target.value)}>
              <option value="">Todos los estados</option>
              {Object.entries(ESTADO_RESERVA).map(([valor, { etiqueta }]) => (
                <option key={valor} value={valor}>{etiqueta}</option>
              ))}
            </Select>
          </label>
          <label className="block text-base font-semibold text-brand-ink sm:col-span-2">
            Buscar
            <span className="relative block">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-brand-muted" aria-hidden="true" />
              <Input
                type="search"
                className={CAMPO + " pl-10"}
                placeholder="Código o nombre del cliente"
                value={texto}
                onChange={(e) => setTexto(e.target.value)}
                maxLength={60}
              />
            </span>
          </label>
        </div>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      {cargando && !datos ? (
        <LoadingPage message="Cargando las reservas…" />
      ) : grupos.length === 0 && !error ? (
        <EmptyState
          icon={CalendarX}
          title={hayFiltros ? "No hay reservas con estos filtros" : vacio}
          description={hayFiltros ? "Prueba con otro estado o borra la búsqueda." : "Cuando alguien reserve, aparecerá aquí con su fecha y hora."}
        />
      ) : (
        <div className="space-y-6" aria-busy={cargando}>
          {grupos.map((grupo) => {
            const { titulo, detalle } = encabezadoDia(grupo.fecha, hoy);
            return (
              <div key={grupo.fecha} className="space-y-3" data-dia-reservas={grupo.fecha}>
                <h4 className="flex flex-wrap items-baseline gap-x-3 border-b-2 border-brand-line pb-2 font-display text-xl font-extrabold text-brand-ink">
                  {titulo}
                  {detalle && <span className="text-base font-semibold text-brand-muted">{detalle}</span>}
                </h4>
                <ul className="space-y-3">
                  {grupo.reservas.map((r) => (
                    <FilaReserva key={r.id} reserva={r} hoy={hoy} procesando={procesando} onAccion={onAccion} />
                  ))}
                </ul>
              </div>
            );
          })}
        </div>
      )}

      {datos && datos.total > 0 && (
        <Paginador total={datos.total} page={datos.page} pages={datos.pages} onChange={setPagina} cargando={cargando} etiqueta="reservas" />
      )}
    </section>
  );
}
