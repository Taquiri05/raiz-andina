import api from "./api";

const cabeceras = (tokenSeguimiento) =>
  tokenSeguimiento ? { "X-Seguimiento-Token": tokenSeguimiento } : {};

export const comprobanteService = {
  /** GET /api/pedidos/:id/comprobante — constancia interna de pago (HU-29). */
  obtener: (pedidoId, tokenSeguimiento) =>
    api.get(`/pedidos/${pedidoId}/comprobante`, { headers: cabeceras(tokenSeguimiento) }).then((r) => r.data),

  /**
   * GET /api/pedidos/:id/comprobante.pdf como Blob. Un enlace simple no puede mandar el JWT ni el token
   * de invitado, por eso se pide con las mismas cabeceras y se entrega como descarga.
   */
  descargarPdf: (pedidoId, tokenSeguimiento) =>
    api
      .get(`/pedidos/${pedidoId}/comprobante.pdf`, {
        headers: cabeceras(tokenSeguimiento),
        responseType: "blob",
      })
      .then((r) => r.data),
};
