import { Bike, Clock3, Store, UserRound, UtensilsCrossed, ChevronRight, MessageSquareText } from "lucide-react";
import { MODALIDAD_LABELS } from "@/utils/constants";
import { esPedidoAntiguoKds, nivelTiempoKds, textoTiempoKds } from "@/utils/tiempoKds";
import { cn } from "@/lib/utils";

const ACENTOS = {
  RECIBIDO: "border-l-[var(--kds-oro)]",
  EN_PREPARACION: "border-l-[var(--ra-acento)]",
  LISTO: "border-l-[var(--kds-exito)]",
};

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
      className={cn(
        "flex flex-col gap-4 rounded-[12px] border border-l-8 border-[var(--kds-borde)] bg-[var(--kds-tarjeta)] p-4 shadow-[var(--ra-sombra-tarjeta)] lg:p-5",
        "focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-[var(--kds-foco)] focus-visible:ring-offset-2 focus-visible:ring-offset-[var(--kds-fondo)]",
        nivel === "demorado" && "border-[var(--kds-error)]",
        ACENTOS[pedido.estado] || "border-l-[var(--kds-borde)]"
      )}
    >
      <div className="space-y-2">
        <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-2">
          <span className="min-w-0 break-words font-display text-2xl font-extrabold tracking-wide text-[var(--kds-texto)] xl:text-3xl">
            {pedido.codigo}
          </span>
          <span
            className={cn(
              "inline-flex w-fit items-center gap-1.5 rounded-full border px-2.5 py-1 text-sm font-semibold tabular-nums",
              tiempo.clases
            )}
          >
            <Clock3 className="h-4 w-4 shrink-0" aria-hidden="true" />
            {tiempo.prefijo}
            {enListo ? "Listo " : ""}
            {textoTiempoKds(minutosMostrados)}
          </span>
        </div>

        <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-lg font-bold text-[var(--kds-texto)]">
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
        <p className="text-sm font-semibold text-[var(--kds-texto-suave)]">Estado: {pedido.estado === "EN_PREPARACION" ? "En preparación" : pedido.estado[0] + pedido.estado.slice(1).toLowerCase()}</p>
      </div>

      <ul className="space-y-3 border-t border-[var(--kds-borde)] pt-4">
        {pedido.items.map((item, i) => (
          <li key={i} className="flex items-start gap-3">
            <span className="min-w-[2.25rem] text-right font-display text-3xl font-extrabold leading-none tabular-nums text-[var(--kds-oro)]">
              {item.cantidad}
              <span className="sr-only">×</span>
            </span>
            <span className="min-w-0 flex-1 text-lg font-semibold leading-snug text-[var(--kds-texto)]">
              {item.nombre_producto}
              {item.nota && (
                <span className="mt-1.5 flex items-start gap-1.5 rounded-md border border-[var(--kds-oro)] bg-[var(--kds-oro)]/15 px-2 py-1.5 text-base font-semibold italic text-[var(--kds-texto)]">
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
          className={cn(
            "mt-1 inline-flex min-h-14 w-full items-center justify-center gap-2 rounded-[10px]",
            "bg-brand-accent px-4 py-3 text-lg font-bold text-brand-surface",
            "transition duration-150 ease-out active:scale-[0.97]",
            "hover:bg-brand-accent-hover disabled:pointer-events-none disabled:opacity-50 focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-[var(--kds-foco)] focus-visible:ring-offset-2 focus-visible:ring-offset-[var(--kds-superficie)]"
          )}
        >
          {ETIQUETAS_BOTON[siguienteEstado]}
          <ChevronRight className="h-5 w-5" aria-hidden="true" />
        </button>
      )}
    </article>
  );
}
