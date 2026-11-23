"""Devolución manual (V18, V18c): el administrador registra que devolvió el dinero por fuera de la pasarela.

Aplica a un pago ONLINE CONFIRMADO. Pago a REEMBOLSADO con `mp_refund_id` nulo, `reembolsado_at` y `reembolsado_por`
(se distingue de un reembolso real); NO llama a la pasarela. Según el estado del pedido (orden de bloqueos pago → pedido):

- CANCELADO (V18): cualquier método online; no cancela nada ni publica `pago_reembolsado` (no hay nada que revertir).
- RECIBIDO / EN_PREPARACION / LISTO (V18c, D1): SOLO método no reembolsable. En la MISMA transacción se cancela el pedido
  con la cancelación común (stock solo desde RECIBIDO; el cupón vuelve por `pedido_estado_cambiado`). No se publica
  `pago_reembolsado` (D3): los puntos se acreditan al ENTREGAR, así que no hay nada que revertir.
- ENTREGADO (V18c, D2): SOLO método no reembolsable; el pedido no cambia. Se publica `pago_reembolsado` una vez (D3) para
  que Fidelización revierta los puntos acreditados al entregar (idempotente y no-op si no hubo).
"""
from dataclasses import dataclass
from typing import Any, Callable

from app.core.application import Clock
from app.core.domain.tiempo import a_columna
from app.modules.pagos.application.reembolso import AuditarReembolso, CancelacionDePedido, RepositorioReembolsos
from app.modules.pagos.domain.reembolso import (
    ESTADOS_ACTIVOS,
    METODOS_REEMBOLSABLES,
    pago_no_confirmado,
    pago_no_encontrado,
    reembolso_automatico_disponible,
    validar_motivo_obligatorio,
    ya_reembolsado,
    evento_pago_reembolsado,
)
from decimal import Decimal

ORIGEN_DEVOLUCION_MANUAL = "devolucion_manual"
PublicarEvento = Callable[[str, dict[str, Any]], None]


@dataclass(slots=True)
class RegistrarDevolucionManual:
    repositorio: RepositorioReembolsos
    clock: Clock
    auditar: AuditarReembolso
    cancelacion: CancelacionDePedido | None = None
    publicar: PublicarEvento | None = None

    def ejecutar(self, pago_id: int, *, usuario_id: int, sede_alcance: int | None, motivo: Any) -> dict[str, Any]:
        motivo = validar_motivo_obligatorio(motivo)
        if sede_alcance is not None:
            sede_pago = self.repositorio.sede_del_pago(pago_id)
            if sede_pago is None or sede_pago != sede_alcance:
                raise pago_no_encontrado()  # 404 uniforme para el pago de otra sede
        eventos: list[tuple[str, dict[str, Any]]] = []
        with self.repositorio.transaccion():
            pago = self.repositorio.bloquear_pago(pago_id)  # 1.º el PAGO
            if pago is None:
                raise pago_no_encontrado()
            pedido = self.repositorio.bloquear_pedido(pago["pedido_id"])  # 2.º el PEDIDO
            if pedido is None or (sede_alcance is not None and pedido["sede_id"] != sede_alcance):
                raise pago_no_encontrado()
            if pago["canal"] != "ONLINE" or pedido["modalidad"] == "EN_MESA":
                raise pago_no_encontrado()
            if pago["estado"] == "REEMBOLSADO":
                raise ya_reembolsado()
            if pago["estado"] != "CONFIRMADO":
                raise pago_no_confirmado()
            estado_previo = pedido["estado"]
            if estado_previo != "CANCELADO" and pago["metodo"] in METODOS_REEMBOLSABLES:
                raise reembolso_automatico_disponible()  # D1: tarjeta y Yape tienen su camino automático
            cancela = estado_previo in ESTADOS_ACTIVOS
            ahora = a_columna(self.clock.now())
            self.repositorio.marcar_reembolsado(pago_id, None, ahora, usuario_id)
            self.repositorio.marcar_pedido_reembolsado(pedido["id"])
            monto = float(pago["monto"])
            estado_final = estado_previo
            if cancela:
                datos = self.cancelacion.cancelar(
                    pedido["id"], f"Devolución manual: {motivo}"[:200], usuario_id, estado_previo == "RECIBIDO"
                )
                estado_final = "CANCELADO"
                eventos.append(("pedido_estado_cambiado", datos))
            if estado_previo == "ENTREGADO":  # D3: los puntos se acreditan al entregar
                evento = evento_pago_reembolsado(
                    pago_id=pago_id, pedido_id=pedido["id"], codigo=pedido["codigo"], sede_id=pedido["sede_id"],
                    monto=Decimal(str(pago["monto"])), origen=ORIGEN_DEVOLUCION_MANUAL,
                )
                eventos.append((evento.nombre, dict(evento.datos)))
        if self.publicar is not None:
            for nombre, datos in eventos:
                self.publicar(nombre, datos)
        self.auditar(
            usuario_id, pedido["sede_id"], "REEMBOLSAR", "pagos", pago_id,
            {"estado": "CONFIRMADO", "monto": monto},
            {"estado": "REEMBOLSADO", "monto": monto, "pedido_id": pedido["id"], "motivo": motivo, "manual": True,
             "estado_pedido_previo": estado_previo, "pedido_cancelado": cancela},
        )
        return {
            "pago": {"id": pago_id, "estado": "REEMBOLSADO", "monto": monto, "manual": True,
                     "reembolsado_at": ahora.isoformat()},
            "pedido": {"id": pedido["id"], "codigo": pedido["codigo"], "estado": estado_final,
                       "estado_pago": "REEMBOLSADO"},
            "pedido_cancelado": cancela,
        }
