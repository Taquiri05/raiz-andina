/**
 * Avisos «Pedido listo» del panel del Mozo (RF-NOT-07). El aviso en vivo llega por Socket.IO y se guarda hasta que se
 * descarta; para que nunca sobreviva a lo que avisa, solo se muestra mientras sigue siendo cierto:
 * la mesa no está Libre, tiene su cuenta abierta y ese pedido sigue en «Listo» (no se entregó ni se canceló).
 */

const cuentaDeMesa = (mesa, cuentas) => (mesa?.cuenta ? cuentas.find((c) => c.id === mesa.cuenta.id) : undefined);

/** Avisos en vivo que todavía corresponden a un pedido «Listo» de una mesa con cuenta abierta. */
export function avisosVigentes(avisos, mesas, cuentas) {
  return (avisos || []).filter((aviso) => {
    const mesa = (mesas || []).find((m) => m.id === aviso.mesa_id);
    if (!mesa || mesa.estado === "LIBRE") return false;
    const cuenta = cuentaDeMesa(mesa, cuentas || []);
    const pedido = cuenta?.pedidos?.find((p) => p.id === aviso.pedido_id);
    return pedido?.estado === "LISTO";
  });
}

/** Ids de las mesas con un pedido «Listo» por llevar (por la cuenta abierta o por un aviso vigente). */
export function mesasConPedidoListo(avisos, mesas, cuentas) {
  const ids = new Set();
  for (const mesa of mesas || []) {
    if (mesa.estado === "LIBRE") continue;
    const cuenta = cuentaDeMesa(mesa, cuentas || []);
    if (cuenta?.pedidos?.some((p) => p.estado === "LISTO")) ids.add(mesa.id);
  }
  avisosVigentes(avisos, mesas, cuentas).forEach((a) => ids.add(a.mesa_id));
  return ids;
}
