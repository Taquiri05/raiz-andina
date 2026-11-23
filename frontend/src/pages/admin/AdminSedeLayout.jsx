import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { LogOut, Home, ChefHat, UtensilsCrossed, ClipboardList, PackagePlus, BellRing, Armchair, BarChart3, ImageIcon, ListOrdered } from "lucide-react";
import { useAuthStore } from "@/store/authStore";
import { authService } from "@/services/authService";
import { sedeService } from "@/services/sedeService";
import { getErrorMessage } from "@/services/api";
import { usePedidosDemorados } from "@/hooks/usePedidosDemorados";
import { ROLES } from "@/utils/constants";
import { Select } from "@/components/ui/Select";
import { Button } from "@/components/ui/Button";
import { LoadingPage, Alert } from "@/components/ui/Spinner";
import { ErrorBoundary } from "@/components/ui/ErrorBoundary";
import { cn } from "@/lib/utils";
import { formatearNombre } from "@/utils/nombres";

const ETIQUETA_ESTADO_ALERTA = { RECIBIDO: "Recibido", EN_PREPARACION: "En preparación", LISTO: "Listo" };

const TABS = [
  { to: "productos", label: "Productos", icon: UtensilsCrossed },
  { to: "pedidos", label: "Pedidos", icon: ClipboardList },
  { to: "inventario", label: "Inventario", icon: PackagePlus },
  { to: "mesas", label: "Mesas", icon: Armchair },
  { to: "alertas", label: "Alertas", icon: BellRing },
  { to: "reportes", label: "Reportes", icon: BarChart3 },
  { to: "categorias", label: "Categorías", icon: ListOrdered },
  { to: "portada", label: "Portada y galería", icon: ImageIcon },
];

/**
 * /admin/sede — Panel de Administrador de Sede (Paso 13, RF-MEN-03/04/05,
 * RF-PED-07, RF-KDS-06). Header + tabs propios (no el navbar público, igual
 * criterio que el tablero de cocina) y comparte con las dos secciones, vía
 * `useOutletContext`, cuál es la sede administrada:
 *
 * - ADMIN_SEDE: siempre la suya (`usuario.sede_id`) — la UI ni siquiera
 *   ofrece elegir otra, aunque el backend igual la fuerza por el token
 *   (ESC-09).
 * - SUPER_ADMIN: sin sede propia, así que elige una del selector antes de
 *   ver contenido; ninguna sede seleccionada todavía = nada que mostrar.
 */
export default function AdminSedeLayout() {
  const navigate = useNavigate();
  const location = useLocation();
  const tabsRef = useRef(null);
  const { usuario, refreshToken, logout } = useAuthStore();
  const esSuperAdmin = usuario?.rol === ROLES.SUPER_ADMIN;

  const [sedes, setSedes] = useState([]);
  const [sedeSeleccionada, setSedeSeleccionada] = useState(esSuperAdmin ? null : usuario?.sede_id);
  const [cargandoSedes, setCargandoSedes] = useState(esSuperAdmin);
  const [error, setError] = useState("");
  const alertasDemora = usePedidosDemorados(sedeSeleccionada);
  const { nueva, descartarNueva, porDevolver, descartarPorDevolver } = alertasDemora;

  useEffect(() => {
    if (!esSuperAdmin) return;
    sedeService
      .listar()
      .then((datos) => {
        setSedes(datos);
        if (datos.length === 1) setSedeSeleccionada(datos[0].id);
      })
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setCargandoSedes(false));
  }, [esSuperAdmin]);

  useEffect(() => {
    const activa = tabsRef.current?.querySelector('[aria-current="page"]');
    activa?.scrollIntoView({ block: "nearest", inline: "center" });
  }, [location.pathname]);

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
    <div className="panel-personal min-h-screen flex flex-col bg-brand-cream">
      <header className="border-b border-brand-line bg-brand-surface">
        <div className="mx-auto flex w-full max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-4 sm:px-6">
        <div className="flex min-w-0 items-center gap-3">
          <img src="/brand/logo-58.png" srcSet="/brand/logo-58.png 1x, /brand/logo-116.png 2x" width="46" height="46" alt="Raíz Andina" className="h-[42px] w-[42px] shrink-0 rounded-full" />
          <div>
          <h1 className="font-display text-2xl font-extrabold text-brand-ink">Panel de sede</h1>
          <p className="text-base text-brand-muted">
            Conectado como <strong className="text-brand-brick">{formatearNombre(usuario?.nombre)}</strong>{" "}
            <span className="text-sm uppercase tracking-wide text-brand-accent">
              ({usuario?.rol}
              {!esSuperAdmin && usuario?.sede_id ? ` · sede ${usuario.sede_id}` : ""})
            </span>
          </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {esSuperAdmin && (
            <Select
              aria-label="Elegir sede a administrar"
              className="w-48"
              value={sedeSeleccionada ?? ""}
              onChange={(e) => setSedeSeleccionada(e.target.value ? Number(e.target.value) : null)}
              disabled={cargandoSedes}
            >
              <option value="" disabled>
                {cargandoSedes ? "Cargando sedes..." : "Elige una sede"}
              </option>
              {sedes.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.nombre}
                </option>
              ))}
            </Select>
          )}
          {!esSuperAdmin && (
            <Button variant="outline" size="sm" onClick={() => navigate("/cocina")}>
              <ChefHat className="h-4 w-4" />
              Cocina
            </Button>
          )}
          <Button variant="ghost" size="sm" onClick={() => navigate("/")}>
            <Home className="h-4 w-4" />
            Inicio
          </Button>
          <Button variant="outline" size="sm" onClick={handleLogout}>
            <LogOut className="h-4 w-4" />
            Salir
          </Button>
        </div>
        </div>
      </header>

      <nav aria-label="Secciones de administración de sede" className="min-w-0 overflow-hidden border-b border-brand-line bg-brand-surface">
        <div ref={tabsRef} role="region" tabIndex={0} aria-label="Pestañas de administración de sede; desplázate horizontalmente para ver todas las secciones" data-scroll-interno className="mx-auto flex w-full min-w-0 max-w-7xl snap-x snap-mandatory gap-1 overflow-x-auto px-4 pt-2 [scrollbar-width:none] focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent focus-visible:ring-inset [&::-webkit-scrollbar]:hidden sm:px-6 sm:pt-4">
        {TABS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              cn(
                "flex min-h-12 shrink-0 snap-start items-center gap-2 whitespace-nowrap rounded-t-[10px] border-b-4 px-3 py-2.5 text-base font-bold transition-colors sm:px-5",
                isActive
                  ? "border-brand-accent bg-brand-cream text-brand-accent"
                  : "border-transparent text-brand-muted hover:bg-brand-cream hover:text-brand-ink"
              )
            }
          >
            <Icon className="h-5 w-5" aria-hidden="true" />
            {label}
            {to === "alertas" && alertasDemora.total > 0 && (
              <span
                data-contador-alertas
                className="ml-1 rounded-full bg-brand-error px-2 py-0.5 text-sm font-bold text-white"
              >
                <span aria-hidden="true">{alertasDemora.total}</span>
                <span className="sr-only">{alertasDemora.total} alertas hoy</span>
              </span>
            )}
          </NavLink>
        ))}
        </div>
        <p className="mx-auto max-w-7xl px-4 pb-2 text-sm text-brand-muted sm:hidden">Desliza para ver más secciones.</p>
      </nav>

      <main className="min-w-0 flex-1 p-4 sm:p-6 lg:py-8">
        <div className="mx-auto w-full max-w-7xl">
        {error && <Alert variant="error" className="mb-4">{error}</Alert>}

        {porDevolver && (
          <Alert variant="warning" className="mb-4" data-alerta-por-devolver>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span>
                <strong>Pago por devolver:</strong> el pedido {porDevolver.codigo} se pagó después de cancelarse y no se
                pudo devolver automáticamente ({porDevolver.motivo}).
              </span>
              <span className="flex items-center gap-3">
                <Link to="/admin/sede/pedidos" onClick={descartarPorDevolver} className="min-h-11 inline-flex items-center underline focus-visible:outline focus-visible:outline-2">
                  Ver pedidos
                </Link>
                <button type="button" onClick={descartarPorDevolver} className="min-h-11 underline focus-visible:outline focus-visible:outline-2">
                  Cerrar
                </button>
              </span>
            </div>
          </Alert>
        )}

        {nueva && (
          <Alert variant="error" className="mb-4" data-alerta-nueva>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span>
                <strong>Pedido demorado:</strong> {nueva.codigo} lleva más de {nueva.umbral_min} min sin
                avanzar desde «{ETIQUETA_ESTADO_ALERTA[nueva.estado] || nueva.estado}».
              </span>
              <span className="flex items-center gap-3">
                <Link to="/admin/sede/alertas" onClick={descartarNueva} className="min-h-11 inline-flex items-center underline focus-visible:outline focus-visible:outline-2">
                  Ver alertas
                </Link>
                <button type="button" onClick={descartarNueva} className="min-h-11 underline focus-visible:outline focus-visible:outline-2">
                  Cerrar
                </button>
              </span>
            </div>
          </Alert>
        )}

        {esSuperAdmin && cargandoSedes ? (
          <LoadingPage message="Cargando sedes..." />
        ) : esSuperAdmin && !sedeSeleccionada ? (
          <div className="py-16 text-center text-brand-muted">
            Elige una sede arriba para administrar sus productos y pedidos.
          </div>
        ) : (
          <ErrorBoundary resetKey={location.pathname}>
            <Outlet context={{ sedeId: sedeSeleccionada, esSuperAdmin, alertasDemora }} />
          </ErrorBoundary>
        )}
        </div>
      </main>
    </div>
  );
}
