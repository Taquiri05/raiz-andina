import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { authService } from "@/services/authService";
import { useAuthStore } from "@/store/authStore";

export function useCerrarSesion() {
  const navigate = useNavigate();
  const refreshToken = useAuthStore((s) => s.refreshToken);
  const logout = useAuthStore((s) => s.logout);
  const [cerrando, setCerrando] = useState(false);

  const cerrarSesion = async () => {
    setCerrando(true);
    try {
      await authService.logout(refreshToken);
    } catch {
      // La sesión local también se cierra si el servidor ya invalidó el token.
    } finally {
      logout();
      navigate("/login");
    }
  };

  return { cerrarSesion, cerrando };
}
