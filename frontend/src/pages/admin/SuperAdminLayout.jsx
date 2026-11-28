import { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { BarChart3, Home, LogOut, ShieldCheck, SlidersHorizontal, Star, Store, Users } from "lucide-react";
import { useAuthStore } from "@/store/authStore";
import { authService } from "@/services/authService";
import { Button } from "@/components/ui/Button";
import { formatearNombre } from "@/utils/nombres";
import "./super-admin.css";

const SECCIONES = [
  { to: "sedes", label: "Sedes", icon: Store },
  { to: "usuarios", label: "Cuentas", icon: Users },
  { to: "parametros", label: "Parámetros", icon: SlidersHorizontal },
  { to: "fidelizacion", label: "Fidelización", icon: Star },
  { to: "reportes", label: "Reportes", icon: BarChart3 },
  { to: "auditoria", label: "Auditoría", icon: ShieldCheck },
];

export default function SuperAdminLayout() {
  const navigate = useNavigate();
  const { usuario, refreshToken, logout } = useAuthStore();
  const [saliendo, setSaliendo] = useState(false);

  const handleLogout = async () => {
    setSaliendo(true);
    try {
      await authService.logout(refreshToken);
    } catch {
      // También se cierra la sesión local cuando ya venció en el servidor.
    }
    logout();
    navigate("/login");
  };

  return (
    <div className="panel-personal super-admin">
      <a href="#contenido-super-admin" className="super-admin-salto">Saltar al contenido</a>
      <header className="super-admin-cabecera">
        <div className="super-admin-cabecera-interior">
          <div className="super-admin-identidad">
            <img src="/brand/logo-116.png" width="58" height="58" alt="" />
            <div className="min-w-0">
              <h1>Panel de Súper Administrador</h1>
              {usuario?.nombre && <p>Conectado como <strong>{formatearNombre(usuario.nombre)}</strong></p>}
            </div>
          </div>
          <div className="super-admin-sesion">
            <Link to="/" className="super-admin-inicio"><Home aria-hidden="true" /> Inicio</Link>
            <Button type="button" onClick={handleLogout} className="super-admin-salir" disabled={saliendo}>
              <LogOut aria-hidden="true" /> {saliendo ? "Saliendo…" : "Salir"}
            </Button>
          </div>
        </div>
      </header>

      <aside className="super-admin-lateral">
        <div className="super-admin-marca">
          <img src="/brand/logo-116.png" width="52" height="52" alt="" />
          <div><strong>Raíz Andina</strong><span>Cocina ayacuchana</span></div>
        </div>
        <nav aria-label="Secciones de Súper Administración" className="super-admin-nav">
          {SECCIONES.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to}>
              <Icon aria-hidden="true" /> {label}
            </NavLink>
          ))}
        </nav>
      </aside>

      <main id="contenido-super-admin" className="super-admin-contenido" tabIndex={-1}>
        <Outlet />
      </main>
    </div>
  );
}
