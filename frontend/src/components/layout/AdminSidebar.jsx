import { NavLink } from "react-router-dom";
import {
  LayoutDashboard,
  Calendar,
  ShoppingBag,
  UtensilsCrossed,
  Grid3X3,
} from "lucide-react";
import { useAuthStore } from "@/store/authStore";
import { ROLES } from "@/utils/constants";
import { cn } from "@/lib/utils";

const links = [
  { to: "/admin/sede/reportes", label: "Reportes", icon: LayoutDashboard, adminOnly: true },
  { to: "/admin/reservas", label: "Reservas", icon: Calendar },
  { to: "/admin/takeaway", label: "Takeaway", icon: ShoppingBag },
  { to: "/admin/platillos", label: "Platillos", icon: UtensilsCrossed, adminOnly: true },
  { to: "/admin/mesas", label: "Mesas", icon: Grid3X3, adminOnly: true },
];

export function AdminSidebar() {
  const usuario = useAuthStore((s) => s.usuario);

  const visibleLinks = links.filter((l) => !l.adminOnly || usuario?.rol === ROLES.ADMIN_SEDE);

  return (
    <aside className="hidden w-64 shrink-0 border-r border-brand-line bg-brand-surface lg:block">
      <div className="border-b border-brand-line p-6">
        <h2 className="font-display text-lg font-bold text-brand-brick">
          {usuario?.rol === 'ADMIN' ? 'Panel Admin' : 'Panel Recepcionista'}
        </h2>
        <p className="mt-1 text-sm text-brand-muted">
          {usuario?.rol === 'ADMIN' ? 'Gestión del restaurante' : 'Operaciones del día'}
        </p>
      </div>
      <nav className="p-4 space-y-1">
        {visibleLinks.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/admin/sede/reportes"}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-3 px-4 py-2.5 rounded-lg text-sm font-medium transition-colors",
                isActive
                  ? "bg-brand-brick text-white"
                  : "text-brand-muted hover:bg-brand-cream hover:text-brand-ink"
              )
            }
          >
            <Icon className="h-4 w-4" />
            {label}
          </NavLink>
        ))}
      </nav>
    </aside>
  );
}

export function AdminMobileNav() {
  const usuario = useAuthStore((s) => s.usuario);
  const visibleLinks = links.filter((l) => !l.adminOnly || usuario?.rol === ROLES.ADMIN_SEDE);

  return (
    <nav className="lg:hidden flex gap-2 overflow-x-auto pb-4 px-4 -mx-4">
      {visibleLinks.map(({ to, label, icon: Icon }) => (
        <NavLink
          key={to}
          to={to}
            end={to === "/admin/sede/reportes"}
          className={({ isActive }) =>
            cn(
              "flex min-h-11 shrink-0 items-center gap-1.5 rounded-[10px] border px-3 py-2 text-sm font-medium whitespace-nowrap",
              isActive
                ? "bg-brand-brick text-white"
                : "bg-brand-surface text-brand-muted border border-brand-line"
            )
          }
        >
          <Icon className="h-3.5 w-3.5" />
          {label}
        </NavLink>
      ))}
    </nav>
  );
}
