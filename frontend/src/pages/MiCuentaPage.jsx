import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bike, CalendarClock, CalendarDays, ChartNoAxesColumnIncreasing, Package, Star, Store, UserRound, Utensils } from "lucide-react";
import { authService } from "@/services/authService";
import { pedidoService } from "@/services/pedidoService";
import { CancelarPedido } from "@/components/pedidos/CancelarPedido";
import { formatearFechaHora12 } from "@/utils/fechaHora";
import { getErrorMessage } from "@/services/api";
import { formatearPrecio } from "@/utils/formatters";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Alert, EmptyState, Spinner } from "@/components/ui/Spinner";
import { PuntosFidelizacion } from "@/components/fidelizacion/PuntosFidelizacion";
import { MisReservas } from "@/components/reservas/MisReservas";
import { MiListaEspera } from "@/components/reservas/MiListaEspera";
import { RepetirPedido } from "@/components/pedidos/RepetirPedido";
import { PerfilCliente } from "@/components/cuentas/PerfilCliente";
import "./mi-cuenta.css";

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

const ACCION = "inline-flex min-h-11 w-full items-center justify-center rounded-lg px-4 text-sm font-bold transition focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold sm:w-auto";
const ACCION_SECUNDARIA = "cuenta-pedido-enlace " + ACCION;

const SECCIONES = [
  { id: "resumen", etiqueta: "Resumen", Icono: ChartNoAxesColumnIncreasing },
  { id: "puntos", etiqueta: "Puntos", Icono: Star },
  { id: "reservas", etiqueta: "Reservas", Icono: CalendarDays },
  { id: "pedidos", etiqueta: "Pedidos", Icono: Package },
];

function seccionActual() {
  const id = window.location.hash.slice(1);
  return SECCIONES.some((seccion) => seccion.id === id) ? id : "resumen";
}

function NavegacionSecciones() {
  const [activa, setActiva] = useState(seccionActual);

  useEffect(() => {
    const sincronizar = () => setActiva(seccionActual());
    window.addEventListener("hashchange", sincronizar);
    return () => window.removeEventListener("hashchange", sincronizar);
  }, []);

  return (
    <nav className="cuenta-navegacion" aria-label="Secciones de Mi cuenta">
      <ul>
        {SECCIONES.map(({ id, etiqueta, Icono }) => (
          <li key={id}>
            <a href={"#" + id} aria-current={activa === id ? "location" : undefined}>
              <Icono aria-hidden="true" /> {etiqueta}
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
  const modalidad = { DELIVERY: [Bike, "Delivery"], EN_MESA: [Utensils, "En mesa"], RECOJO: [Store, "Recojo en sede"] };
  const [Icono, etiqueta] = modalidad[pedido.modalidad] ?? modalidad.RECOJO;
  return (
    <article data-pedido={pedido.codigo} className="cuenta-pedido" data-cancelado={cancelado}>
      <div className="cuenta-pedido-info">
        <div className="flex flex-wrap items-center gap-2">
          <h3>{pedido.codigo}</h3>
          <Badge variant={varianteEstado(pedido.estado)}>{ETIQUETAS_ESTADO[pedido.estado] || pedido.estado}</Badge>
          <Badge variant={varianteEstado(pedido.estado_pago)}>{ETIQUETAS_PAGO[pedido.estado_pago] || pedido.estado_pago}</Badge>
        </div>
        <p className="cuenta-pedido-meta">
          <span className="inline-flex items-center gap-1.5">
            <Icono className="h-4 w-4" aria-hidden="true" />
            {etiqueta}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <CalendarClock className="h-4 w-4" aria-hidden="true" />
            {formatearFecha(pedido.created_at)}
          </span>
        </p>
      </div>

      <p className="cuenta-pedido-total">{formatearPrecio(pedido.total)}</p>

      <div className="cuenta-pedido-acciones">
        <Link to={"/pedido/" + encodeURIComponent(pedido.codigo) + "/seguimiento"} className={ACCION_SECUNDARIA}>
          Seguir pedido
        </Link>
        {conComprobante && (
          <Link to={"/pedido/" + encodeURIComponent(pedido.codigo) + "/comprobante"} className={ACCION_SECUNDARIA}>
            Ver comprobante
          </Link>
        )}
        {pedido.modalidad !== "EN_MESA" && <RepetirPedido pedidoId={pedido.id} />}
        <CancelarPedido
          pedido={pedido}
          tamano="sm"
          className="min-h-11 w-full border-transparent bg-transparent text-brand-muted underline underline-offset-4 shadow-none hover:bg-brand-cream hover:text-brand-error"
          onCancelado={onCancelado}
        />
      </div>
    </article>
  );
}

export default function MiCuentaPage() {
  const [cuentaPuntos, setCuentaPuntos] = useState(null);
  const [perfil, setPerfil] = useState(null);
  const [errorPerfil, setErrorPerfil] = useState("");
  const [pedidos, setPedidos] = useState([]);
  const [paginacion, setPaginacion] = useState(null);
  const [pagina, setPagina] = useState(1);
  const [cargandoPedidos, setCargandoPedidos] = useState(true);
  const [errorPedidos, setErrorPedidos] = useState("");

  useEffect(() => {
    let vigente = true;
    authService.getPerfil()
      .then((datos) => { if (vigente) setPerfil(datos); })
      .catch((err) => { if (vigente) setErrorPerfil(getErrorMessage(err)); });
    return () => { vigente = false; };
  }, []);

  useEffect(() => {
    let vigente = true;
    setCargandoPedidos(true);
    setErrorPedidos("");
    pedidoService.listarMisPedidos(pagina)
      .then((historial) => {
        if (!vigente) return;
        setPedidos(historial.pedidos || []);
        setPaginacion(historial.paginacion || null);
      })
      .catch((err) => { if (vigente) setErrorPedidos(getErrorMessage(err)); })
      .finally(() => { if (vigente) setCargandoPedidos(false); });
    return () => { vigente = false; };
  }, [pagina]);

  return (
    <div className="cuenta-pagina">
      <header className="cuenta-portada">
        <div className="cuenta-ancho cuenta-portada-texto">
          <UserRound aria-hidden="true" />
          <h1>Mi <span>cuenta</span></h1>
          <p>Consulta tus datos, tus puntos, tus reservas y el historial de tus pedidos.</p>
        </div>
      </header>

      <div className="cuenta-ancho cuenta-contenido">
        <div id="resumen">
          {perfil ? <PerfilCliente perfil={perfil} cuentaPuntos={cuentaPuntos} /> : (
            <div className="cuenta-panel cuenta-panel-cuerpo">
              {errorPerfil ? <Alert variant="error">{errorPerfil}</Alert> : <Spinner label="Cargando tu perfil" />}
            </div>
          )}
        </div>

        <NavegacionSecciones />

        <div id="puntos">
          <PuntosFidelizacion onCuenta={setCuentaPuntos} />
        </div>

        <div className="cuenta-actividad">
          <div id="reservas" className="cuenta-reservas">
            <MisReservas />
            <MiListaEspera />
          </div>

          <section id="pedidos" className="cuenta-panel" aria-labelledby="historial-title">
            <h2 id="historial-title" className="cuenta-franja"><Package aria-hidden="true" /> Mis pedidos</h2>
            <div className="cuenta-panel-cuerpo" aria-busy={cargandoPedidos}>
              {cargandoPedidos && !paginacion && pedidos.length === 0 && <Spinner label="Cargando tus pedidos" />}
              {errorPedidos && <Alert variant="error">{errorPedidos}</Alert>}

              {pedidos.length === 0 && !cargandoPedidos && !errorPedidos && (
                <EmptyState
                  icon={Package}
                  title="Aún no tienes pedidos"
                  description="Cuando realices un pedido con esta cuenta, aparecerá aquí para que puedas seguirlo."
                  action={
                    <Link to="/#carta" className={ACCION + " bg-brand-orange text-brand-surface hover:bg-brand-brick"}>
                      Ver la carta
                    </Link>
                  }
                />
              )}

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

              {paginacion && paginacion.total_paginas > 1 && (
                <nav aria-label="Paginación de pedidos" className="cuenta-paginacion">
                  <Button
                    type="button"
                    variant="outline"
                    disabled={cargandoPedidos || paginacion.pagina <= 1}
                    onClick={() => setPagina(paginacion.pagina - 1)}
                  >
                    Anterior
                  </Button>
                  <p className="text-sm text-brand-muted text-center">
                    Página {paginacion.pagina} de {paginacion.total_paginas}
                  </p>
                  <Button
                    type="button"
                    variant="outline"
                    disabled={cargandoPedidos || paginacion.pagina >= paginacion.total_paginas}
                    onClick={() => setPagina(paginacion.pagina + 1)}
                  >
                    Siguiente
                  </Button>
                </nav>
              )}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
