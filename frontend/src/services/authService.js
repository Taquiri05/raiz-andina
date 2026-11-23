import api from "./api";

export const authService = {
  /** POST /api/auth/registro — Registro de cliente (RF-AUT-01). */
  registro: (datos) => api.post("/auth/registro", datos).then((r) => r.data),

  login: (email, password) =>
    api.post("/auth/login", { email, password }).then((r) => r.data),

  /** Envía el refresh_token para que el backend también lo revoque (RF-AUT-04). */
  logout: (refreshToken) =>
    api
      .post("/auth/logout", refreshToken ? { refresh_token: refreshToken } : {})
      .then((r) => r.data),

  /** POST /api/auth/refresh — usa el refresh token, no el access token (RF-AUT-03). */
  refresh: (refreshToken) =>
    api
      .post(
        "/auth/refresh",
        {},
        { headers: { Authorization: `Bearer ${refreshToken}` } }
      )
      .then((r) => r.data),

  /** POST /api/auth/recuperar — Pide el enlace de recuperación (RF-AUT-07). */
  recuperar: (email) => api.post("/auth/recuperar", { email }).then((r) => r.data),

  /** POST /api/auth/restablecer — Fija la nueva contraseña con el token del correo (RF-AUT-07). */
  restablecer: (token, nuevaContrasena) =>
    api
      .post("/auth/restablecer", { token, nueva_contraseña: nuevaContrasena })
      .then((r) => r.data),

  getPerfil: () => api.get("/auth/perfil").then((r) => r.data),

  cambiarPassword: (password_actual, password_nueva) =>
    api.put("/auth/cambiar-password", { password_actual, password_nueva }).then((r) => r.data),
};
