import api from "./api";

/** RF-AUT-08 — gestión de cuentas de personal, exclusiva de SUPER_ADMIN. */
export const usuarioService = {
  /** GET /api/usuarios — todos los usuarios con último acceso y creación (el panel filtra al personal). */
  listar: () => api.get("/usuarios").then((r) => r.data),

  crear: (datos) => api.post("/usuarios", datos).then((r) => r.data),

  /** PUT /api/usuarios/:id — nombre, correo y teléfono (el rol no cambia). */
  actualizar: (id, datos) => api.put(`/usuarios/${id}`, datos).then((r) => r.data),

  /** PATCH /api/usuarios/:id/estado — `confirmarSinAdmin` acepta dejar la sede sin administrador activo. */
  cambiarEstado: (id, activo, confirmarSinAdmin = false) =>
    api.patch(`/usuarios/${id}/estado`, { activo, ...(confirmarSinAdmin ? { confirmar_sin_admin: true } : {}) }).then((r) => r.data),

  /** POST /api/usuarios/:id/sede — solo sedes activas; cierra las sesiones de la cuenta. */
  cambiarSede: (id, sedeId, confirmarSinAdmin = false) =>
    api.post(`/usuarios/${id}/sede`, { sede_id: sedeId, ...(confirmarSinAdmin ? { confirmar_sin_admin: true } : {}) }).then((r) => r.data),

  /** POST /api/usuarios/:id/restablecer-password — envía el enlace al correo; nunca devuelve una contraseña. */
  restablecerPassword: (id) => api.post(`/usuarios/${id}/restablecer-password`).then((r) => r.data),
};
