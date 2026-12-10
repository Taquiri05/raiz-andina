import { Link, useLocation } from "react-router-dom";
import { House, Utensils, ShoppingBag, ShoppingCart, Calendar, LogIn, LogOut, LayoutDashboard, MapPin, Menu, X } from "lucide-react";
import { useState } from "react";
import { useAuthStore } from "@/store/authStore";
import { useCartStore } from "@/store/cartStore";
import { useCarritoStore } from "@/store/carritoStore";
import { useSedeStore } from "@/store/sedeStore";
import { ROLES } from "@/utils/constants";
import { Button } from "@/components/ui/Button";
import { useCerrarSesion } from "@/hooks/useCerrarSesion";
import { formatearNombre } from "@/utils/nombres";
import "./navbar-carta.css";

const navLinks = [
  { to: "/", label: "Inicio", icon: House },
  { to: "/#carta", label: "Carta", icon: Utensils },
  { to: "/reservas", label: "Reservas", icon: Calendar },
  { to: "/takeaway", label: "Takeaway", icon: ShoppingBag },
];

/** A dónde apunta el botón "Panel" según el rol (ADR-09). */
function rutaPanel(rol) {
  if (rol === ROLES.SUPER_ADMIN) return "/super-admin";
  if (rol === ROLES.ADMIN_SEDE) return "/admin/sede/pedidos";
  if (rol === ROLES.COCINA) return "/cocina";
  if (rol === ROLES.MOZO) return "/mozo";
  return null;
}

export function Navbar() {
  const location = useLocation();
  const { isAuthenticated, usuario } = useAuthStore();
  const { cerrarSesion, cerrando } = useCerrarSesion();
  const totalItems = useCartStore((s) => s.totalItems());
  const totalCarrito = useCarritoStore((s) => s.totalItems());
  const sede = useSedeStore((s) => s.sede);
  const [menuOpen, setMenuOpen] = useState(false);
  const panel = rutaPanel(usuario?.rol);
  const enCarta = location.pathname === "/";
  const enSedes = location.pathname === "/elegir-sede";
  const enReservas = location.pathname === "/reservas" || /^\/reservas\/codigo(?:\/[^/]+)?\/?$/.test(location.pathname);
  const barraOscura = enCarta || enSedes || enReservas
    || ["/takeaway", "/carrito", "/pedido/confirmacion", "/checkout/pago", "/mi-cuenta"].includes(location.pathname)
    || /^\/takeaway\/estado\/[^/]+$/.test(location.pathname)
    || /^\/pedido\/[^/]+\/(seguimiento|comprobante)$/.test(location.pathname);
  let destinoActivo = location.pathname;
  if (enReservas) destinoActivo = "/reservas";
  if (enCarta && location.hash === "#carta") destinoActivo = "/#carta";

  return (
    <header className={`sticky top-0 z-50 shadow-card${barraOscura ? " navbar-carta" : ""}`}>
      <div className="bg-brand-surface border-b border-brand-wood/60">
        <div className="navbar-contenedor max-w-[1320px] mx-auto px-[22px] sm:px-[34px] lg:px-12">
        <div className="navbar-fila flex items-center justify-between min-h-[72px] lg:min-h-[92px]">
          <Link to="/" className="group flex min-w-0 items-center gap-3 sm:gap-4 font-display text-brand-ink rounded-[14px] focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent focus-visible:ring-offset-2">
            <img src="/brand/logo-116.png" width="116" height="116" alt="Raíz Andina" className="h-[52px] w-[52px] sm:h-[62px] sm:w-[62px] lg:h-[72px] lg:w-[72px] shrink-0 rounded-full ring-2 ring-brand-gold/70 ring-offset-2 ring-offset-brand-surface shadow-card transition-transform duration-200 ease-out group-hover:scale-[1.04] motion-reduce:transition-none motion-reduce:group-hover:scale-100" />
            <span className="flex min-w-0 flex-col leading-none">
              <span className={`navbar-marca truncate text-[1.65rem] sm:text-3xl lg:text-[2.1rem] font-extrabold tracking-tight${barraOscura ? "" : " text-brand-brick"}`}>Raíz Andina</span>
              <span className="navbar-subtitulo mt-1 hidden text-xs font-medium uppercase tracking-[0.22em] text-brand-muted sm:block">Cocina ayacuchana</span>
            </span>
          </Link>

          <nav className="navbar-enlaces hidden md:flex items-center gap-1">
            {navLinks.map(({ to, label, icon: Icon }) => (
              <Link
                key={to}
                to={to}
                aria-current={destinoActivo === to ? "page" : undefined}
                className={`group relative flex items-center gap-2 px-4 py-2.5 rounded-lg font-display text-[1.05rem] font-semibold tracking-tight transition-colors focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent after:absolute after:bottom-0 after:left-4 after:right-4 after:h-[3px] after:origin-left after:rounded-full after:bg-brand-accent after:transition-transform after:duration-200 motion-reduce:after:transition-none hover:text-brand-accent hover:after:scale-x-100 ${
                  destinoActivo === to
                    ? "text-brand-accent after:scale-x-100"
                    : "text-brand-ink after:scale-x-0"
                }`}
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
                {label}
                {to === "/takeaway" && totalItems > 0 && (
                  <span className="ml-1 bg-brand-orange text-white text-xs rounded-full h-5 w-5 flex items-center justify-center">
                    {totalItems}
                  </span>
                )}
              </Link>
            ))}
          </nav>

          <div className="navbar-utilidades hidden md:flex items-center gap-3">
            <Link
              to="/elegir-sede"
              aria-current={enSedes ? "page" : undefined}
              className="navbar-enlace-sede relative flex items-center gap-1.5 px-3 py-2.5 rounded-lg font-display text-base font-semibold text-brand-ink transition-colors hover:text-brand-accent focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent after:absolute after:bottom-0 after:left-3 after:right-3 after:h-[3px] after:origin-left after:scale-x-0 after:rounded-full after:bg-brand-accent after:transition-transform after:duration-200 motion-reduce:after:transition-none hover:after:scale-x-100"
            >
              <MapPin className="h-4 w-4" aria-hidden="true" />
              <span className="truncate">{sede?.nombre || "Elegir sede"}</span>
            </Link>
            <Link
              to="/carrito"
              aria-current={location.pathname === "/carrito" ? "page" : undefined}
              className="relative flex items-center gap-1.5 px-3 py-2.5 rounded-lg text-brand-ink hover:bg-brand-orange-light hover:text-brand-accent transition duration-150 ease-out active:scale-[0.97] focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent"
              aria-label={totalCarrito > 0 ? `Carrito, ${totalCarrito} ${totalCarrito === 1 ? "producto" : "productos"}` : "Carrito"}
            >
              <ShoppingCart className="h-5 w-5" />
              {totalCarrito > 0 && (
                  <span className="absolute -top-1 -right-1 bg-brand-accent text-brand-surface text-xs rounded-full h-5 w-5 flex items-center justify-center">
                  {totalCarrito}
                </span>
              )}
            </Link>
            {panel && (
              <Link to={panel} className="navbar-panel inline-flex min-h-11 items-center justify-center gap-2 rounded-[10px] bg-brand-accent px-3 text-sm font-semibold text-brand-surface hover:bg-brand-accent-hover focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent">
                <LayoutDashboard className="h-4 w-4" aria-hidden="true" />
                Panel
              </Link>
            )}
            {isAuthenticated ? (
              <div className="flex items-center gap-3">
                {usuario?.rol === ROLES.CLIENTE ? (
                  <Link
                    to="/mi-cuenta"
                    className="text-sm text-brand-muted hover:text-brand-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-accent rounded"
                  >
                    {formatearNombre(usuario?.nombre)}
                  </Link>
                ) : (
                  <span className="text-sm text-brand-muted">{formatearNombre(usuario?.nombre)}</span>
                )}
                <Button variant="ghost" size="sm" onClick={cerrarSesion} disabled={cerrando}>
                  <LogOut className="h-4 w-4" />
                  Salir
                </Button>
              </div>
            ) : (
              <Link to="/login" className="inline-flex min-h-11 items-center justify-center gap-2 rounded-[10px] bg-brand-accent px-3 text-sm font-semibold text-brand-surface hover:bg-brand-accent-hover focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent">
                <LogIn className="h-4 w-4" aria-hidden="true" />
                Ingresar
              </Link>
            )}
          </div>

          <button
            className="navbar-menu md:hidden inline-flex min-h-11 min-w-11 items-center justify-center rounded-lg text-brand-ink hover:bg-brand-orange-light focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-accent"
            onClick={() => setMenuOpen(!menuOpen)}
            aria-label={menuOpen ? "Cerrar menú" : "Abrir menú"}
            aria-expanded={menuOpen}
            aria-controls={menuOpen ? "navbar-navegacion-movil" : undefined}
          >
            {menuOpen ? <X className="h-6 w-6" /> : <Menu className="h-6 w-6" />}
          </button>
        </div>

        {menuOpen && (
          <nav id="navbar-navegacion-movil" className="navbar-enlaces-movil md:hidden pb-4 space-y-1 text-brand-ink">
            {navLinks.map(({ to, label, icon: Icon }) => (
              <Link
                key={to}
                to={to}
                aria-current={destinoActivo === to ? "page" : undefined}
                onClick={() => setMenuOpen(false)}
                className="flex min-h-11 items-center gap-2 px-4 py-3 rounded-lg font-display text-lg font-semibold hover:bg-brand-orange-light focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-accent"
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
                {label}
              </Link>
            ))}
            <Link
              to="/elegir-sede"
              aria-current={enSedes ? "page" : undefined}
              onClick={() => setMenuOpen(false)}
              className="flex min-h-11 items-center gap-2 px-4 py-3 rounded-lg font-display text-lg font-semibold hover:bg-brand-orange-light focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-accent"
            >
              <MapPin className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span className="min-w-0 break-words">{sede?.nombre || "Elegir sede"}</span>
            </Link>
            <Link
              to="/carrito"
              aria-current={location.pathname === "/carrito" ? "page" : undefined}
              onClick={() => setMenuOpen(false)}
              className="flex min-h-11 items-center gap-2 px-4 py-3 rounded-lg font-display text-lg font-semibold hover:bg-brand-orange-light focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-accent"
            >
              <ShoppingCart className="h-4 w-4" />
              Carrito
              {totalCarrito > 0 && (
                <span className="bg-brand-accent text-brand-surface text-xs rounded-full h-5 w-5 flex items-center justify-center">
                  {totalCarrito}
                </span>
              )}
            </Link>
            {panel && (
              <Link to={panel} onClick={() => setMenuOpen(false)} className="block min-h-11 px-4 py-3 rounded-lg hover:bg-brand-orange-light focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-accent">
                Panel
              </Link>
            )}
            {isAuthenticated ? (
              <>
                {usuario?.rol === ROLES.CLIENTE && (
                  <Link
                    to="/mi-cuenta"
                    onClick={() => setMenuOpen(false)}
                    className="block min-h-11 px-4 py-3 rounded-lg hover:bg-brand-orange-light focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-accent"
                  >
                    Mi cuenta
                  </Link>
                )}
                <button onClick={cerrarSesion} disabled={cerrando} className="w-full min-h-11 text-left px-4 py-3 rounded-lg hover:bg-brand-orange-light focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-accent">
                  Cerrar sesión
                </button>
              </>
            ) : (
              <Link to="/login" onClick={() => setMenuOpen(false)} className="block min-h-11 px-4 py-3 rounded-lg hover:bg-brand-orange-light focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-accent">
                Ingresar
              </Link>
            )}
          </nav>
        )}
        </div>
      </div>

    </header>
  );
}
