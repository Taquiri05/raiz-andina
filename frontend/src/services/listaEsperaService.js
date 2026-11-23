import api from "./api";

/** Cabecera propia del invitado; el cliente con sesión usa su JWT (lo agrega el interceptor). */
const cabecera = (token) => (token ? { headers: { "X-Reserva-Token": token } } : {});

/** API de la lista de espera de reservas (HU-38). */
export const listaEsperaService = {
  /** POST /api/reservas/lista-espera — registrado (JWT) o invitado (recibe `token_seguimiento` una vez). */
  inscribir: (datos) => api.post("/reservas/lista-espera", datos).then((r) => r.data),

  consultar: (id, token) => api.get(`/reservas/lista-espera/${id}`, cabecera(token)).then((r) => r.data),

  salir: (id, token) => api.post(`/reservas/lista-espera/${id}/cancelar`, null, cabecera(token)).then((r) => r.data),

  /** GET /api/reservas/lista-espera/mias — entradas activas del cliente con sesión. */
  mias: () => api.get("/reservas/lista-espera/mias").then((r) => r.data),
};
