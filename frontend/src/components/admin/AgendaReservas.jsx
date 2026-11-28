import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ArrowRight, CalendarClock, CalendarDays, CalendarX, Clock, ListFilter, Phone, Search, Users, UtensilsCrossed } from "lucide-react";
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
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Alert, Spinner } from "@/components/ui/Spinner";
import "./agenda-reservas.css";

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
    <li className="sede-agenda-reserva" data-reserva-dia={reserva.codigo_confirmacion} data-cancelada={cancelada}>
      <div className="sede-agenda-hora">
        <Clock aria-hidden="true" />
        <time dateTime={reserva.fecha + "T" + reserva.hora}>{formatearHora12(reserva.hora)}</time>
      </div>
      <div className="sede-agenda-cliente">
        <div className="sede-agenda-identidad">
          <strong>{formatearNombre(reserva.cliente_nombre)}</strong>
          <Badge variant={info.variante}>{info.etiqueta}</Badge>
        </div>
        <p className="sede-agenda-codigo">{reserva.codigo_confirmacion}</p>
        <div className="sede-agenda-meta">
          {personas && <span><Users aria-hidden="true" /> {personas}</span>}
          {reserva.mesa?.numero != null && (
            <span><UtensilsCrossed aria-hidden="true" /> Mesa {reserva.mesa.numero}{tipo ? " · " + tipo : ""}</span>
          )}
          {telefono && (
            <span><Phone aria-hidden="true" /> {telefono}</span>
          )}
        </div>
      </div>

      {activa && (
        <div className="sede-agenda-acciones">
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
            <Button size="sm" variant="outline" className="min-h-11" disabled={procesando || !esHoy}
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
  const solicitud = useRef(0);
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
    const id = ++solicitud.current;
    setCargando(true);
    setError("");
    try {
      const resultado = await salonService.listarAgenda(parametros);
      if (solicitud.current === id) setDatos(resultado);
    } catch (err) {
      if (solicitud.current === id) setError(getErrorMessage(err));
    } finally {
      if (solicitud.current === id) setCargando(false);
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

  const periodo = ATAJOS.find((a) => a.id === atajo);
  const hayFiltros = Boolean(estado || busqueda);
  const puedeRestablecer = Boolean(estado || texto || atajo !== "desde_hoy");
  const restablecer = () => {
    setAtajo("desde_hoy");
    setDesde("");
    setHasta("");
    setEstado("");
    setTexto("");
    setBusqueda("");
    setPagina(1);
  };

  return (
    <section aria-labelledby="reservas-titulo" className="sede-agenda">
      <header className="sede-agenda-cabecera">
        <span className="sede-agenda-icono"><CalendarClock aria-hidden="true" /></span>
        <div>
          <h3 id="reservas-titulo">Agenda de reservas</h3>
          <p>Consulta reservas por fecha y registra la llegada de los clientes.</p>
        </div>
        <span className="sede-agenda-hoy"><CalendarDays aria-hidden="true" /> Hoy, {formatearFechaLima(hoy)}</span>
      </header>

      <div className="sede-agenda-filtros">
        <h4><ListFilter aria-hidden="true" /> Filtros</h4>
        <label className="sede-agenda-buscar">
          Buscar
          <span className="relative block">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-brand-muted" aria-hidden="true" />
            <Input type="search" className={CAMPO} placeholder="Código o cliente" value={texto}
              onChange={(e) => setTexto(e.target.value)} maxLength={60} />
          </span>
        </label>
        <div className="sede-agenda-periodo">
          <span>Período</span>
          <div role="group" aria-label="Rango de fechas" className="sede-agenda-atajos">
            {ATAJOS.map((a) => (
              <button
                key={a.id}
                type="button"
                aria-pressed={atajo === a.id}
                onClick={() => cambiar(setAtajo)(a.id)}
              >
                {a.etiqueta}
              </button>
            ))}
          </div>
        </div>

        <div className="sede-agenda-campos">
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
          <label className="sede-agenda-estado">
            Estado
            <Select className={CAMPO} value={estado} onChange={(e) => cambiar(setEstado)(e.target.value)}>
              <option value="">Todos los estados</option>
              {Object.entries(ESTADO_RESERVA).map(([valor, { etiqueta }]) => (
                <option key={valor} value={valor}>{etiqueta}</option>
              ))}
            </Select>
          </label>
        </div>
        {puedeRestablecer && <Button variant="outline" className="min-h-11" onClick={restablecer}>Restablecer filtros</Button>}
      </div>

      <div className="sede-agenda-resultados" aria-busy={cargando}>
        <div className="sede-agenda-resultados-titulo">
          <h4>{periodo.etiqueta}</h4>
          <span role="status">{!cargando && !error && datos && `${datos.total} ${datos.total === 1 ? "reserva" : "reservas"}`}</span>
        </div>

        {error && (
          <Alert variant="error" className="sede-agenda-error">
            <span>{error}</span><Button variant="outline" onClick={cargar}>Reintentar</Button>
          </Alert>
        )}
        {cargando && grupos.length === 0 ? (
          <p className="sede-agenda-cargando" role="status"><Spinner /> Cargando las reservas…</p>
        ) : !error && grupos.length === 0 ? (
          <div className="sede-agenda-vacio">
            <span className="sede-agenda-vacio-icono"><CalendarX aria-hidden="true" /></span>
            <h5>{hayFiltros ? "No hay reservas con estos filtros" : periodo.vacio}</h5>
            <p>{hayFiltros ? "Prueba con otro estado o borra la búsqueda." : "Cuando alguien reserve, aparecerá aquí con su fecha y hora."}</p>
            {!hayFiltros && (
              <Button variant="outline" className="min-h-11" onClick={() => cambiar(setAtajo)(atajo === "anteriores" ? "desde_hoy" : "anteriores")}>
                {atajo === "anteriores" ? "Ver reservas desde hoy" : "Ver reservas anteriores"} <ArrowRight aria-hidden="true" />
              </Button>
            )}
          </div>
        ) : !error && (
          <div className="sede-agenda-dias">
            {grupos.map((grupo) => {
              const { titulo, detalle } = encabezadoDia(grupo.fecha, hoy);
              return (
                <div key={grupo.fecha} className="sede-agenda-dia" data-dia-reservas={grupo.fecha}>
                  <h5><CalendarDays aria-hidden="true" /> {titulo}{detalle && <span>{detalle}</span>}</h5>
                  <ul>
                    {grupo.reservas.map((r) => (
                      <FilaReserva key={r.id} reserva={r} hoy={hoy} procesando={procesando || cargando} onAccion={onAccion} />
                    ))}
                  </ul>
                </div>
              );
            })}
          </div>
        )}

        {!error && datos && datos.total > 0 && (
          <Paginador total={datos.total} page={datos.page} pages={datos.pages} onChange={setPagina} cargando={cargando} etiqueta="reservas" />
        )}
      </div>
    </section>
  );
}
