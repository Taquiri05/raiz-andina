import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Home, LogOut, Radio, WifiOff, AlertTriangle, LayoutDashboard } from "lucide-react";
import { useAuthStore } from "@/store/authStore";
import { authService } from "@/services/authService";
import { useTableroCocina } from "@/hooks/useTableroCocina";
import { ColumnaKds } from "@/components/cocina/ColumnaKds";
import { COLUMNAS_KDS, ROLES } from "@/utils/constants";
import { esPedidoAntiguoKds } from "@/utils/tiempoKds";
import { Spinner } from "@/components/ui/Spinner";
import { formatearNombre } from "@/utils/nombres";

/**
 * /cocina — Tablero de cocina en tiempo real (RF-KDS-01 a 05, HU-31/32).
 *
 * Pantalla pensada para mirarse de reojo bajo presión: fondo oscuro de alto
 * contraste (no la marca clara del resto del sitio), tipografía grande y
 * columnas fijas. Cocina y Administrador de Sede comparten este mismo
 * tablero (ver App.jsx); marcar "Entregado" es RF-KDS-06, y vive en el panel
 * de Administrador de Sede (Paso 13, /admin/sede/pedidos) — de ahí el enlace
 * visible solo para ese rol, nunca para COCINA.
 */
export default function TableroCocinaPage() {
  const navigate = useNavigate();
  const { usuario, refreshToken, logout } = useAuthStore();
  const { pedidos, cargando, error, conectado, avanzarPedido } = useTableroCocina();
  const [idsEnVuelo, setIdsEnVuelo] = useState(new Set());

  const handleAvanzar = async (pedido, siguienteEstado) => {
    setIdsEnVuelo((prev) => new Set(prev).add(pedido.id));
    try {
      await avanzarPedido(pedido, siguienteEstado);
    } finally {
      setIdsEnVuelo((prev) => {
        const copia = new Set(prev);
        copia.delete(pedido.id);
        return copia;
      });
    }
  };

  // Los contadores solo cuentan pedidos activos: los antiguos (más de 24 h) van en su bloque aparte.
  const contar = (estado) => pedidos.filter((p) => p.estado === estado && !esPedidoAntiguoKds(p)).length;
  const resumen = [
    { etiqueta: "Pendientes", valor: contar("RECIBIDO"), punto: "bg-[var(--kds-oro)]" },
    { etiqueta: "En preparación", valor: contar("EN_PREPARACION"), punto: "bg-[var(--ra-acento)]" },
    { etiqueta: "Listos", valor: contar("LISTO"), punto: "bg-[var(--kds-exito)]" },
  ];

  const handleLogout = async () => {
    try {
      await authService.logout(refreshToken);
    } catch {
      /* token ya inválido/expirado: igual cerramos sesión localmente */
    }
    logout();
    navigate("/login");
  };

  return (
    <div className="tema-cocina flex min-h-screen flex-col overflow-x-hidden bg-[var(--kds-fondo)] text-[var(--kds-texto)] md:h-screen md:overflow-hidden">
      <header className="flex shrink-0 flex-wrap items-center justify-between gap-x-4 gap-y-3 border-b border-[var(--kds-borde)] bg-[var(--kds-superficie)] px-4 py-3 md:px-6">
        <div className="min-w-0">
          <h1 className="font-display text-3xl font-extrabold text-[var(--kds-texto)]">Tablero de cocina</h1>
          <p className="mt-0.5 flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-base text-[var(--kds-texto-suave)]">
            <span>Conectado como <strong className="text-[var(--kds-texto)]">{formatearNombre(usuario?.nombre)}</strong></span>
            <span className="max-w-full truncate rounded-full border border-[var(--kds-borde)] px-2.5 py-0.5 text-sm font-bold uppercase tracking-wide text-[var(--kds-oro)]" title={`${usuario?.rol}${usuario?.sede_id ? ` · sede ${usuario.sede_id}` : ""}`}>
              {usuario?.rol}{usuario?.sede_id ? ` · sede ${usuario.sede_id}` : ""}
            </span>
          </p>
        </div>

        <ul className="flex flex-wrap items-center gap-2" aria-label="Resumen de pedidos" data-resumen-kds>
          {resumen.map((r) => (
            <li key={r.etiqueta} className="flex items-center gap-2 rounded-full border border-[var(--kds-borde)] bg-[var(--kds-tarjeta)] py-1.5 pl-3 pr-1.5 text-base font-semibold text-[var(--kds-texto)]">
              <span className={"h-2.5 w-2.5 rounded-full " + r.punto} aria-hidden="true" />
              {r.etiqueta}
              <span className="min-w-8 rounded-full bg-[var(--kds-fondo)] px-2 py-0.5 text-center text-lg font-extrabold tabular-nums">{r.valor}</span>
            </li>
          ))}
        </ul>

        <div className="flex flex-wrap items-center gap-2 md:gap-3">
          <span
            className={`inline-flex items-center gap-2 rounded-full px-3.5 py-2 text-sm font-bold transition-colors duration-200 ${
              conectado
                ? "border border-[var(--kds-exito)] bg-[var(--kds-exito)]/20 text-[var(--kds-texto)]"
                : "border border-[var(--kds-error)] bg-[var(--kds-error)]/25 text-[var(--kds-texto)]"
            }`}
          >
            {conectado ? <Radio className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
            {conectado ? "En vivo" : "Reconectando…"}
          </span>
          {usuario?.rol === ROLES.ADMIN_SEDE && (
            <button
              type="button"
              onClick={() => navigate("/admin/sede")}
            className="inline-flex min-h-11 items-center gap-1.5 rounded-[10px] border-2 border-[var(--kds-oro)] px-3 py-2 text-sm font-medium text-[var(--kds-oro)] transition duration-150 ease-out hover:bg-[var(--kds-oro)] hover:text-brand-ink active:scale-[0.97] focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-[var(--kds-foco)] focus-visible:ring-offset-2 focus-visible:ring-offset-[var(--kds-superficie)]"
            >
              <LayoutDashboard className="h-4 w-4" />
              Panel de sede
            </button>
          )}
          <button
            type="button"
            onClick={() => navigate("/")}
            className="inline-flex min-h-11 items-center gap-1.5 rounded-[10px] px-3 py-2 text-sm font-medium text-[var(--kds-texto-suave)] transition duration-150 ease-out hover:bg-[var(--kds-tarjeta)] hover:text-[var(--kds-texto)] active:scale-[0.97] focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-[var(--kds-foco)] focus-visible:ring-offset-2 focus-visible:ring-offset-[var(--kds-superficie)]"
          >
            <Home className="h-4 w-4" />
            Inicio
          </button>
          <button
            type="button"
            onClick={handleLogout}
            className="inline-flex min-h-11 items-center gap-1.5 rounded-[10px] border-2 border-[var(--kds-borde)] px-3 py-2 text-sm font-medium text-[var(--kds-texto-suave)] transition duration-150 ease-out hover:bg-[var(--kds-tarjeta)] hover:text-[var(--kds-texto)] active:scale-[0.97] focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-[var(--kds-foco)] focus-visible:ring-offset-2 focus-visible:ring-offset-[var(--kds-superficie)]"
          >
            <LogOut className="h-4 w-4" />
            Salir
          </button>
        </div>
      </header>

      {error && (
        <div className="flex items-center gap-2 border-y border-[var(--kds-error)] bg-[var(--kds-error)]/20 px-6 py-3 text-sm text-[var(--kds-texto)]">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}

      <main className="min-h-0 flex-1 p-4 md:p-5">
        {cargando ? (
          <div className="flex items-center justify-center py-24">
            <Spinner size="lg" className="border-[var(--kds-texto)] border-t-transparent" />
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 md:h-full md:grid-cols-3">
            {COLUMNAS_KDS.map((columna) => (
              <ColumnaKds
                key={columna.estado}
                columna={columna}
                pedidos={pedidos.filter((p) => p.estado === columna.estado)}
                onAvanzar={handleAvanzar}
                idsEnVuelo={idsEnVuelo}
              />
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
