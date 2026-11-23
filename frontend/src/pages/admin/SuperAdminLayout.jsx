import { useEffect, useRef } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { LogOut, Home, Building2, Users, SlidersHorizontal, History, Star, BarChart3 } from "lucide-react";
import { useAuthStore } from "@/store/authStore";
import { authService } from "@/services/authService";
import { Button } from "@/components/ui/Button";
import { cn } from "@/lib/utils";
import { formatearNombre } from "@/utils/nombres";

const TABS = [
  { to: "sedes", label: "Sedes", icon: Building2 },
  { to: "usuarios", label: "Cuentas", icon: Users },
  { to: "parametros", label: "Parámetros", icon: SlidersHorizontal },
  { to: "fidelizacion", label: "Fidelización", icon: Star },
  { to: "reportes", label: "Reportes", icon: BarChart3 },
  { to: "auditoria", label: "Auditoría", icon: History },
];

/**
 * /super-admin — Panel de Súper Administrador (Paso 14, RF-ADM-01,
 * RF-AUT-08): gestión de las 3 sedes y de las cuentas de personal
 * (ADMIN_SEDE/COCINA). A diferencia del panel de sede (Paso 13), acá no hay
 * selector de sede — el SUPER_ADMIN administra las 3 a la vez, sin quedar
 * "posicionado" en una en particular.
 */
export default function SuperAdminLayout() {
  const navigate = useNavigate();
  const location = useLocation();
  const tabsRef = useRef(null);
  const { usuario, refreshToken, logout } = useAuthStore();

  const handleLogout = async () => {
    try {
      await authService.logout(refreshToken);
    } catch {
      /* token ya inválido/expirado: igual cerramos sesión localmente */
    }
    logout();
    navigate("/login");
  };

  useEffect(() => {
    const activa = tabsRef.current?.querySelector('[aria-current="page"]');
    activa?.scrollIntoView({ block: "nearest", inline: "center" });
  }, [location.pathname]);

  return (
    <div className="panel-personal min-h-screen flex flex-col bg-brand-cream">
      <header className="border-b border-brand-line bg-brand-surface">
        <div className="mx-auto flex w-full max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-4 sm:px-6">
        <div className="flex min-w-0 items-center gap-3">
          <img src="/brand/logo-58.png" srcSet="/brand/logo-58.png 1x, /brand/logo-116.png 2x" width="46" height="46" alt="Raíz Andina" className="h-[42px] w-[42px] shrink-0 rounded-full" />
          <div>
          <h1 className="font-display text-xl font-bold text-brand-brick">
            <span className="min-[481px]:hidden">Súper Admin</span>
            <span className="max-[480px]:hidden">Panel de Súper Administrador</span>
          </h1>
          <p className="text-sm text-brand-muted">
            Conectado como <strong className="text-brand-brick">{formatearNombre(usuario?.nombre)}</strong>{" "}
            <span className="text-sm uppercase tracking-wide text-brand-accent">
              ({usuario?.rol})
            </span>
          </p>
          </div>
        </div>
        <div className="flex items-center gap-3">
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

      <nav aria-label="Secciones de Súper Administración" className="min-w-0 overflow-hidden border-b border-brand-line bg-brand-surface">
        <div ref={tabsRef} role="region" tabIndex={0} aria-label="Pestañas de Súper Administración; desplázate horizontalmente para ver todas las secciones" data-scroll-interno className="mx-auto flex w-full min-w-0 max-w-7xl snap-x snap-mandatory gap-1 overflow-x-auto px-4 pt-2 [scrollbar-width:none] focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent focus-visible:ring-inset [&::-webkit-scrollbar]:hidden sm:px-6 sm:pt-4">
        {TABS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              cn(
                "flex min-h-11 shrink-0 snap-start items-center gap-1.5 whitespace-nowrap rounded-t-[10px] border-b-2 px-4 py-2.5 text-sm font-medium transition-colors",
                isActive
                  ? "border-brand-accent text-brand-accent"
                  : "border-transparent text-brand-muted hover:text-brand-ink"
              )
            }
          >
            <Icon className="h-4 w-4" />
            {label}
          </NavLink>
        ))}
        </div>
        <p className="mx-auto max-w-7xl px-4 pb-2 text-sm text-brand-muted sm:hidden">Desliza para ver más secciones.</p>
      </nav>

      <main className="min-w-0 flex-1 p-4 sm:p-6">
        <div className="mx-auto w-full max-w-7xl">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
