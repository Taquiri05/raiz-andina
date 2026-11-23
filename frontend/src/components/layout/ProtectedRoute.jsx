import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuthStore } from "@/store/authStore";

/**
 * Protege una rama de rutas (ADR-09: tres experiencias por rol — Cliente,
 * Cocina/Administrador de Sede, Súper Admin).
 *
 * - Sin sesión: redirige a /login (y recuerda a dónde volver).
 * - Con sesión pero rol no incluido en `roles`: redirige a "/" en vez de
 *   ofrecer navegación cruzada entre paneles. El filtrado por `sede_id` de
 *   ADMIN_SEDE/COCINA lo hace el backend con el JWT — este guard solo cubre
 *   qué rutas expone el frontend, no reemplaza esa validación.
 * - Sin `roles`: cualquier usuario autenticado pasa (para rutas que solo
 *   exigen "tener sesión", sea cual sea el rol).
 */
export function ProtectedRoute({ roles }) {
  const location = useLocation();
  const { isAuthenticated, usuario } = useAuthStore();

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  if (roles && !roles.includes(usuario?.rol)) {
    return <Navigate to="/" replace />;
  }

  return <Outlet />;
}
