import { create } from "zustand";
import { persist } from "zustand/middleware";

/**
 * Sesión del usuario (RF-AUT). Guarda el access token (15 min) y el refresh
 * token (7 días) que devuelve el backend en login/registro, más los datos
 * del usuario ya incluidos en esa misma respuesta (id, nombre, email, rol,
 * sede_id) — no hace falta decodificar el JWT a mano en el cliente.
 *
 * `refrescarToken()` es el método que usa el interceptor de axios (ver
 * services/api.js) para renovar el access token cuando una petición
 * responde 401, sin pedirle la contraseña de nuevo al usuario (RF-AUT-03).
 */
export const useAuthStore = create(
  persist(
    (set, get) => ({
      usuario: null,
      accessToken: null,
      refreshToken: null,
      isAuthenticated: false,

      /** `resultado` es la respuesta cruda de /auth/login o /auth/registro. */
      login: ({ usuario, access_token, refresh_token }) => {
        set({
          usuario,
          accessToken: access_token,
          refreshToken: refresh_token,
          isAuthenticated: true,
        });
      },

      logout: () => {
        set({ usuario: null, accessToken: null, refreshToken: null, isAuthenticated: false });
      },

      setUsuario: (usuario) => set({ usuario }),

      /**
       * Pide un access token nuevo con el refresh token guardado (RF-AUT-03).
       * Import dinámico de authService para evitar un ciclo de imports con
       * services/api.js (que a su vez importa este store para leer el token
       * y para desloguear en un 401 sin refresh posible).
       */
      refrescarToken: async () => {
        const { refreshToken } = get();
        if (!refreshToken) {
          throw new Error("No hay una sesión que renovar.");
        }
        const { authService } = await import("@/services/authService");
        const { access_token } = await authService.refresh(refreshToken);
        set({ accessToken: access_token });
        return access_token;
      },

      hasRole: (...roles) => roles.includes(get().usuario?.rol),
      isCliente: () => get().usuario?.rol === "CLIENTE",
      isCocina: () => get().usuario?.rol === "COCINA",
      isAdminSede: () => get().usuario?.rol === "ADMIN_SEDE",
      isSuperAdmin: () => get().usuario?.rol === "SUPER_ADMIN",
      isMozo: () => get().usuario?.rol === "MOZO",
      /** Personal con acceso al panel de una sede: cocina o administrador de sede. */
      isPersonalDeSede: () => ["COCINA", "ADMIN_SEDE"].includes(get().usuario?.rol),
    }),
    {
      name: "auth-storage",
      partialize: (state) => ({
        usuario: state.usuario,
        accessToken: state.accessToken,
        refreshToken: state.refreshToken,
        isAuthenticated: state.isAuthenticated,
      }),
    }
  )
);
