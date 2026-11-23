import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bike, CalendarClock, ClipboardList, Mail, Package, Store } from "lucide-react";
import { authService } from "@/services/authService";
import { pedidoService } from "@/services/pedidoService";
import { CancelarPedido } from "@/components/pedidos/CancelarPedido";
import { formatearFechaHora12 } from "@/utils/fechaHora";
import { getErrorMessage } from "@/services/api";
import { formatearPrecio } from "@/utils/formatters";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { cn } from "@/lib/utils";
import { Alert, EmptyState, LoadingPage } from "@/components/ui/Spinner";
import { PuntosFidelizacion } from "@/components/fidelizacion/PuntosFidelizacion";
import { MisReservas } from "@/components/reservas/MisReservas";
import { MiListaEspera } from "@/components/reservas/MiListaEspera";
import { RepetirPedido } from "@/components/pedidos/RepetirPedido";
import { formatearNombre } from "@/utils/nombres";

const ETIQUETAS_ESTADO = {
  RECIBIDO: "Recibido",
  EN_PREPARACION: "En preparación",
  LISTO: "Listo para recoger",
  ENTREGADO: "Entregado",
  CANCELADO: "Cancelado",
};

const ETIQUETAS_PAGO = {
  PENDIENTE: "Pago pendiente",
  CONFIRMADO: "Pago confirmado",
  FALLIDO: "Pago fallido",
  REEMBOLSADO: "Pago reembolsado",
};

function varianteEstado(estado) {
  if (estado === "ENTREGADO" || estado === "CONFIRMADO") return "success";
  if (estado === "CANCELADO" || estado === "FALLIDO") return "danger";
  if (estado === "LISTO") return "warning";
  return "info";
}

function formatearFecha(fecha) {
  return formatearFechaHora12(fecha) || "Fecha no disponible";
}

const TITULO_SECCION = "font-display text-2xl font-extrabold text-brand-ink sm:text-3xl";
const ACCION = "inline-flex min-h-11 w-full items-center justify-center rounded-lg px-4 text-sm font-bold transition focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold sm:w-auto";
const ACCION_SECUNDARIA = ACCION + " border-2 border-brand-brick text-brand-brick hover:bg-brand-brick hover:text-brand-surface";

const SECCIONES = [
  { id: "resumen", etiqueta: "Resumen" },
  { id: "puntos", etiqueta: "Puntos" },
  { id: "reservas", etiqueta: "Reservas" },
  { id: "pedidos", etiqueta: "Pedidos" },
];

function iniciales(nombre) {
  return (nombre || "?").trim().split(/\s+/).slice(0, 2).map((p) => p.charAt(0).toUpperCase()).join("");
}

/** Pestañas ancladas: se quedan fijas bajo la barra superior y se desplazan en horizontal en móvil. */
function NavegacionSecciones() {
  const [activa, setActiva] = useState("resumen");

  useEffect(() => {
    if (typeof IntersectionObserver === "undefined") return undefined;
    const visibles = new Map();
    const observador = new IntersectionObserver(
      (entradas) => {
        entradas.forEach((e) => visibles.set(e.target.id, e.isIntersecting));
        const primera = SECCIONES.find((sec) => visibles.get(sec.id));
        if (primera) setActiva(primera.id);
      },
      { rootMargin: "-160px 0px -55% 0px" }
    );
    SECCIONES.forEach((sec) => {
      const el = document.getElementById(sec.id);
      if (el) observador.observe(el);
    });
    return () => observador.disconnect();
  }, []);

  return (
    <nav
      aria-label="Secciones de Mi cuenta"
      data-scroll-interno
      className="sticky top-[76px] z-30 overflow-x-auto rounded-xl border border-brand-line bg-brand-surface p-1 shadow-card lg:top-[96px]"
    >
      <ul className="flex min-w-max gap-1 sm:min-w-0">
        {SECCIONES.map((sec) => (
          <li key={sec.id} className="flex-1">
            <a
              href={"#" + sec.id}
              aria-current={activa === sec.id ? "true" : undefined}
              className={cn(
                "flex min-h-11 items-center justify-center rounded-lg px-5 text-base font-bold transition-colors focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold",
                activa === sec.id ? "bg-brand-brick text-brand-surface" : "text-brand-ink hover:bg-brand-cream"
              )}
            >
              {sec.etiqueta}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}

function TarjetaPedido({ pedido, onCancelado }) {
  const cancelado = pedido.estado === "CANCELADO";
  const conComprobante = (pedido.estado_pago === "CONFIRMADO" || pedido.estado_pago === "REEMBOLSADO") && pedido.modalidad !== "EN_MESA";
  const Icono = pedido.modalidad === "DELIVERY" ? Bike : Store;
  return (
    <Card data-pedido={pedido.codigo} className={cn(cancelado && "border-dashed bg-brand-cream shadow-none")}>
      <CardContent className="flex flex-col gap-4 p-4 sm:p-5 lg:flex-row lg:items-center lg:justify-between lg:gap-6">
        <div className="min-w-0 space-y-2 lg:flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className={cn("font-display text-xl font-extrabold tracking-wide", cancelado ? "text-brand-muted" : "text-brand-ink")}>{pedido.codigo}</h3>
            <Badge variant={varianteEstado(pedido.estado)}>{ETIQUETAS_ESTADO[pedido.estado] || pedido.estado}</Badge>
            <Badge variant={varianteEstado(pedido.estado_pago)}>{ETIQUETAS_PAGO[pedido.estado_pago] || pedido.estado_pago}</Badge>
          </div>
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm font-medium text-brand-muted">
            <span className="inline-flex items-center gap-1.5">
              <Icono className="h-4 w-4" aria-hidden="true" />
              {pedido.modalidad === "DELIVERY" ? "Delivery" : "Recojo en sede"}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <CalendarClock className="h-4 w-4" aria-hidden="true" />
              {formatearFecha(pedido.created_at)}
            </span>
          </p>
          <p className={cn("font-display text-2xl font-extrabold tabular-nums", cancelado ? "text-brand-muted" : "text-brand-orange")}>{formatearPrecio(pedido.total)}</p>
        </div>

        <div className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap lg:shrink-0 lg:justify-end">
          <Link to={"/pedido/" + encodeURIComponent(pedido.codigo) + "/seguimiento"} className={ACCION_SECUNDARIA}>
            Seguir pedido
          </Link>
          {conComprobante && (
            <Link to={"/pedido/" + encodeURIComponent(pedido.codigo) + "/comprobante"} className={ACCION_SECUNDARIA}>
              Ver comprobante
            </Link>
          )}
          {pedido.modalidad !== "EN_MESA" && <RepetirPedido pedidoId={pedido.id} className="min-h-11 w-full sm:w-auto" />}
          <CancelarPedido
            pedido={pedido}
            tamano="sm"
            className="min-h-11 w-full border-transparent bg-transparent text-brand-muted underline underline-offset-4 shadow-none hover:bg-brand-cream hover:text-brand-error sm:w-auto"
            onCancelado={onCancelado}
          />
        </div>
      </CardContent>
    </Card>
  );
}

export default function MiCuentaPage() {
  const [cuentaPuntos, setCuentaPuntos] = useState(null);
  const [perfil, setPerfil] = useState(null);
  const [pedidos, setPedidos] = useState([]);
  const [paginacion, setPaginacion] = useState(null);
  const [pagina, setPagina] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let vigente = true;

    async function cargarCuenta() {
      setLoading(true);
      setError("");
      try {
        const [perfilActual, historial] = await Promise.all([
          authService.getPerfil(),
          pedidoService.listarMisPedidos(pagina),
        ]);
        if (!vigente) return;
        setPerfil(perfilActual);
        setPedidos(historial.pedidos || []);
        setPaginacion(historial.paginacion || null);
      } catch (err) {
        if (vigente) setError(getErrorMessage(err));
      } finally {
        if (vigente) setLoading(false);
      }
    }

    cargarCuenta();
    return () => {
      vigente = false;
    };
  }, [pagina]);

  if (loading) return <LoadingPage message="Cargando tu cuenta..." />;

  return (
    <div className="page-container mx-auto max-w-5xl space-y-8">
      <div id="resumen" className="scroll-mt-40 space-y-6">
        <div>
          <h1 className="font-display text-3xl font-extrabold text-brand-ink sm:text-4xl">Mi cuenta</h1>
          <p className="mt-1 text-base font-medium text-brand-muted">Consulta tus datos, tus puntos, tus reservas y el historial de tus pedidos.</p>
        </div>

        {error && <Alert variant="error">{error}</Alert>}

        {perfil && (
          <Card className="shadow-elevated">
            <CardContent className="flex flex-col gap-5 p-5 sm:flex-row sm:items-center sm:justify-between sm:p-6">
              <div className="flex min-w-0 items-center gap-4">
                <div
                  aria-hidden="true"
                  className="flex h-16 w-16 shrink-0 items-center justify-center rounded-full bg-brand-brick font-display text-2xl font-extrabold text-brand-surface"
                >
                  {iniciales(formatearNombre(perfil.nombre))}
                </div>
                <div className="min-w-0">
                  <h2 className="break-words font-display text-2xl font-extrabold text-brand-ink">{formatearNombre(perfil.nombre)}</h2>
                  <p className="mt-1 flex items-center gap-2 break-all text-base font-medium text-brand-muted">
                    <Mail className="h-4 w-4 shrink-0 text-brand-orange" aria-hidden="true" />
                    {perfil.email}
                  </p>
                </div>
              </div>
              {cuentaPuntos && (
                <dl className="grid grid-cols-2 gap-3 sm:min-w-64" data-resumen-puntos>
                  <div className="rounded-xl bg-brand-cream px-4 py-3">
                    <dt className="text-sm font-semibold text-brand-muted">Nivel</dt>
                    <dd className="font-display text-xl font-extrabold text-brand-ink">{cuentaPuntos.nivel_etiqueta}</dd>
                  </div>
                  <div className="rounded-xl bg-brand-cream px-4 py-3">
                    <dt className="text-sm font-semibold text-brand-muted">Puntos</dt>
                    <dd className="font-display text-xl font-extrabold tabular-nums text-brand-orange">{cuentaPuntos.saldo_puntos}</dd>
                  </div>
                </dl>
              )}
            </CardContent>
          </Card>
        )}
      </div>

      <NavegacionSecciones />

      <div id="puntos" className="scroll-mt-40">
        <PuntosFidelizacion onCuenta={setCuentaPuntos} />
      </div>

      <div id="reservas" className="scroll-mt-40 space-y-8">
        <MisReservas />
        <MiListaEspera />
      </div>

      <section id="pedidos" aria-labelledby="historial-title" className="scroll-mt-40">
        <div className="mb-5 flex items-center gap-2">
          <ClipboardList className="h-6 w-6 text-brand-orange" aria-hidden="true" />
          <h2 id="historial-title" className={TITULO_SECCION}>
            Mis pedidos
          </h2>
        </div>

        {pedidos.length === 0 ? (
          <EmptyState
            icon={Package}
            title="Aún no tienes pedidos"
            description="Cuando realices un pedido con esta cuenta, aparecerá aquí para que puedas seguirlo."
            action={
              <Link to="/" className={ACCION + " bg-brand-orange text-brand-surface hover:bg-brand-brick"}>
                Ver la carta
              </Link>
            }
          />
        ) : (
          <div className="space-y-4">
            {pedidos.map((pedido) => (
              <TarjetaPedido
                key={pedido.id}
                pedido={pedido}
                onCancelado={(datos) =>
                  setPedidos((actuales) =>
                    actuales.map((p) =>
                      p.id === pedido.id
                        ? { ...p, estado: "CANCELADO", estado_pago: datos.reembolsado ? "REEMBOLSADO" : p.estado_pago }
                        : p
                    )
                  )
                }
              />
            ))}
          </div>
        )}

        {paginacion && paginacion.total_paginas > 1 && (
          <nav aria-label="Paginación de pedidos" className="mt-6 flex items-center justify-between gap-4">
            <Button
              type="button"
              variant="outline"
              disabled={paginacion.pagina <= 1}
              onClick={() => setPagina((actual) => actual - 1)}
            >
              Anterior
            </Button>
            <p className="text-sm text-brand-muted text-center">
              Página {paginacion.pagina} de {paginacion.total_paginas}
            </p>
            <Button
              type="button"
              variant="outline"
              disabled={paginacion.pagina >= paginacion.total_paginas}
              onClick={() => setPagina((actual) => actual + 1)}
            >
              Siguiente
            </Button>
          </nav>
        )}
      </section>
    </div>
  );
}
