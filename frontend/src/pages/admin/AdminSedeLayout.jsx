import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { LogOut, Home, ChefHat, UtensilsCrossed, ClipboardList, PackagePlus, BellRing, Armchair, BarChart3, ImageIcon, ListOrdered, Store, UserRound } from "lucide-react";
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
import { formatearNombre } from "@/utils/nombres";
import "./panel-sede.css";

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
  const { usuario, refreshToken, logout } = useAuthStore();
  const esSuperAdmin = usuario?.rol === ROLES.SUPER_ADMIN;
  const ruta = location.pathname.replace(/\/$/, "");
  const vistaMesas = !esSuperAdmin && ruta === "/admin/sede/mesas";
  const vistaReportes = ruta === "/admin/sede/reportes";
  const vistaPortada = ruta === "/admin/sede/portada";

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
    <div className={`panel-personal panel-sede${vistaMesas ? " panel-sede-con-plano" : ""}${vistaReportes ? " panel-sede-con-reportes" : ""}`}>
      <header className="panel-sede-cabecera">
        <div className="panel-sede-marca">
          <img src="/brand/logo-116.png" width="116" height="116" alt="" />
          <span><strong>Raíz Andina</strong><small>Cocina ayacuchana</small></span>
        </div>
        <div className="panel-sede-sesion">
          <span className="panel-sede-usuario" title={usuario?.rol}>
            <UserRound aria-hidden="true" /> {formatearNombre(usuario?.nombre)}
          </span>
          {!esSuperAdmin && (
            <Button variant="outline" size="sm" onClick={() => navigate("/cocina")}>
              <ChefHat aria-hidden="true" /> Cocina
            </Button>
          )}
          <Button variant="ghost" size="sm" onClick={() => navigate("/")}>
            <Home aria-hidden="true" /> Inicio
          </Button>
          <Button variant="outline" size="sm" onClick={handleLogout}>
            <LogOut aria-hidden="true" /> Salir
          </Button>
        </div>
      </header>

      <div className="panel-sede-cuerpo">
        <aside className="panel-sede-lateral">
          <div className="panel-sede-ubicacion">
            <Store aria-hidden="true" />
            {esSuperAdmin ? (
              <Select
                aria-label="Elegir sede a administrar"
                value={sedeSeleccionada ?? ""}
                onChange={(e) => setSedeSeleccionada(e.target.value ? Number(e.target.value) : null)}
                disabled={cargandoSedes}
              >
                <option value="" disabled>
                  {cargandoSedes ? "Cargando sedes..." : "Elige una sede"}
                </option>
                {sedes.map((sede) => (
                  <option key={sede.id} value={sede.id}>{sede.nombre}</option>
                ))}
              </Select>
            ) : (
              <div><strong>Sede {sedeSeleccionada}</strong><span>Administración de sede</span></div>
            )}
          </div>
          <nav aria-label="Secciones de administración de sede" className="panel-sede-nav">
            {TABS.map(({ to, label, icon: Icon }) => (
              <NavLink key={to} to={to} className="panel-sede-nav-enlace">
                <Icon aria-hidden="true" />
                <span>{label}</span>
                {to === "alertas" && alertasDemora.total > 0 && (
                  <span data-contador-alertas className="panel-sede-contador">
                    <span aria-hidden="true">{alertasDemora.total}</span>
                    <span className="sr-only">{alertasDemora.total} alertas hoy</span>
                  </span>
                )}
              </NavLink>
            ))}
          </nav>
        </aside>

        <main className="panel-sede-main">
          <div className="panel-sede-ancho">
            {!vistaMesas && !((vistaReportes || vistaPortada) && sedeSeleccionada) && <div className="panel-sede-titulo">
              <span><Store aria-hidden="true" /></span>
              <div>
                <h1>Panel de sede</h1>
                <p>Gestiona los productos, pedidos, inventario y operaciones de tu sede.</p>
              </div>
            </div>}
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
                Elige una sede para administrar sus productos y pedidos.
              </div>
            ) : (
              <ErrorBoundary resetKey={location.pathname}>
                <Outlet context={{ sedeId: sedeSeleccionada, esSuperAdmin, alertasDemora }} />
              </ErrorBoundary>
            )}
          </div>
        </main>
      </div>
    </div>
  );
}
