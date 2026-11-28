import { Bike, Clock3, Store, UserRound, UtensilsCrossed, ChevronRight, MessageSquareText } from "lucide-react";
import { MODALIDAD_LABELS } from "@/utils/constants";
import { esPedidoAntiguoKds, nivelTiempoKds, textoTiempoKds } from "@/utils/tiempoKds";
import { cn } from "@/lib/utils";

const ETIQUETAS_BOTON = {
  EN_PREPARACION: "Empezar preparación",
  LISTO: "Marcar listo",
};

const ICONOS_MODALIDAD = { DELIVERY: Bike, EN_MESA: UtensilsCrossed, RECOJO: Store };

/** Etiqueta discreta del tiempo: sin color hasta acercarse al objetivo, ámbar al acercarse, rojo solo al pasarse, gris si es antiguo. */
const ESTILOS_TIEMPO = {
  normal: { clases: "border-[var(--kds-borde)] bg-transparent text-[var(--kds-texto-suave)]", prefijo: "" },
  atencion: { clases: "border-[var(--kds-oro)] bg-[var(--kds-oro)]/20 text-[var(--kds-texto)]", prefijo: "Atención · " },
  demorado: { clases: "border-[var(--kds-error)] bg-[var(--kds-error)]/30 text-[var(--kds-texto)]", prefijo: "Demorado · " },
  antiguo: { clases: "border-[var(--kds-borde)] bg-[var(--kds-superficie)] text-[var(--kds-texto-suave)]", prefijo: "Antiguo · " },
};

export function PedidoCard({ pedido, siguienteEstado, onAvanzar, avanzando }) {
  const ModalidadIcon = ICONOS_MODALIDAD[pedido.modalidad] || Store;
  // En «Listo» importa cuánto lleva esperando la entrega, no cuánto hace que se creó.
  const enListo = pedido.estado === "LISTO";
  const minutosMostrados = enListo ? pedido.minutosEnEstado : pedido.minutosTranscurridos;
  const nivel = esPedidoAntiguoKds(pedido) ? "antiguo" : nivelTiempoKds(minutosMostrados);
  const tiempo = ESTILOS_TIEMPO[nivel];

  return (
    <article
      data-animar-tarjeta-kds
      data-codigo={pedido.codigo}
      data-nivel-tiempo={nivel}
      tabIndex={0}
      className="kds-tarjeta"
    >
      <div className="space-y-2">
        <div className="kds-fila-codigo">
          <span className="kds-codigo">
            {pedido.codigo}
          </span>
          <span
            className={cn(
              "kds-tiempo",
              tiempo.clases
            )}
          >
            <Clock3 className="h-4 w-4 shrink-0" aria-hidden="true" />
            {tiempo.prefijo}
            {enListo ? "Listo " : ""}
            {textoTiempoKds(minutosMostrados)}
          </span>
        </div>

        <p className="kds-modalidad">
          <ModalidadIcon className="h-5 w-5 shrink-0 text-[var(--kds-oro)]" aria-hidden="true" />
          {pedido.modalidad === "EN_MESA" && pedido.mesaNumero != null
            ? `Mesa ${pedido.mesaNumero}`
            : MODALIDAD_LABELS[pedido.modalidad] || pedido.modalidad}
          {pedido.clienteNombreCorto && (
            <span className="inline-flex items-center gap-1.5 font-semibold text-[var(--kds-texto-suave)]" data-cliente-kds>
              <span aria-hidden="true">·</span>
              <UserRound className="h-4 w-4 shrink-0" aria-hidden="true" />
              {pedido.clienteNombreCorto}
            </span>
          )}
        </p>
        <p className="sr-only">Estado: {pedido.estado === "EN_PREPARACION" ? "En preparación" : pedido.estado[0] + pedido.estado.slice(1).toLowerCase()}</p>
      </div>

      <ul className="kds-platos">
        {pedido.items.map((item, i) => (
          <li key={i}>
            <span className="kds-cantidad">
              {item.cantidad}
              <span> ×</span>
            </span>
            <span className="kds-plato">
              {item.nombre_producto}
              {item.nota && (
                <span className="kds-nota">
                  <MessageSquareText className="mt-0.5 h-4 w-4 shrink-0 text-[var(--kds-oro)]" aria-hidden="true" />
                  <span>"{item.nota}"</span>
                </span>
              )}
            </span>
          </li>
        ))}
      </ul>

      {siguienteEstado && (
        <button
          type="button"
          onClick={() => onAvanzar(pedido, siguienteEstado)}
          disabled={avanzando}
          className="kds-avanzar"
        >
          {ETIQUETAS_BOTON[siguienteEstado]}
          <ChevronRight className="h-5 w-5" aria-hidden="true" />
        </button>
      )}
    </article>
  );
}
