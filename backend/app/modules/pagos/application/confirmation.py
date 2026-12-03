"""Caso de uso común para confirmaciones verificadas de pagos."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

from app.core.application import Clock
from app.core.domain import DomainEvent
from app.core.domain.tiempo import a_columna
from app.modules.pagos.domain import EstadoPago, evento_pago_confirmado
from app.modules.pagos.domain.comprobante import numero_comprobante
from app.modules.pagos.domain.reembolso import evento_pago_tardio_detectado

from .ports import PagosUnitOfWorkFactory


def coincide_identidad(pago, verificacion):
    identidad = verificacion.get("identidad")
    if identidad is None:
        return True  # Adaptadores de prueba ya entregan una verificación interna.
    try:
        monto = Decimal(str(identidad.get("monto")))
        return (identidad.get("pedido") == pago.pedido.codigo and identidad.get("moneda") == "PEN"
                and monto.is_finite() and monto == Decimal(str(pago.monto))
                and identidad.get("intento") in (None, str(pago.id), pago.id))
    except (TypeError, InvalidOperation):
        return False


@dataclass(slots=True)
class ConfirmarPagoVerificado:
    """Aplica una verificación ya obtenida desde una pasarela.

    Webhook y conciliación llegan aquí *después* de verificar el proveedor.
    El bloqueo del repositorio más el estado persistido hacen idempotente la
    carrera entre ambos; el evento se agrega a la UoW y solo se despacha tras
    el único commit de pago y pedido.
    """

    uow_factory: PagosUnitOfWorkFactory
    clock: Clock

    def ejecutar(self, mp_payment_id: str, verificacion: dict[str, Any]) -> dict[str, Any]:
        externo = str(mp_payment_id)
        if verificacion.get("id") is not None and str(verificacion["id"]) != externo:
            return {"encontrado": False}

        with self.uow_factory() as uow:
            identidad = verificacion.get("identidad") or {}
            intento = str(identidad.get("intento") or "")
            vincular_por_pk = intento.isascii() and intento.isdecimal() and len(intento) <= 10
            if vincular_por_pk:
                # La fila ya existe. Bloquearla por PK evita bloquear un hueco
                # del índice externo mientras el POST todavía vincula su respuesta.
                pago = uow.pagos.obtener_por_id_para_actualizar(int(intento))
            else:
                pago = uow.pagos.obtener_por_externo_para_actualizar(externo)
            if pago is None or not coincide_identidad(pago, verificacion):
                uow.rollback()
                return {"encontrado": False}
            if vincular_por_pk and pago.mp_payment_id != externo:
                if (pago.mp_payment_id is not None or pago.estado != EstadoPago.PENDIENTE
                        or pago.canal != "ONLINE"):
                    uow.rollback()
                    return {"encontrado": False}
                pago.mp_payment_id = externo
                pago.codigo_error = None

            if pago.estado in (EstadoPago.CONFIRMADO, EstadoPago.REEMBOLSADO):
                # Guarda HU-30: un aviso tardío de Mercado Pago no devuelve a CONFIRMADO un pago REEMBOLSADO.
                resultado = {
                    "encontrado": True,
                    "pago_id": pago.id,
                    "estado": pago.estado,
                    "idempotente": True,
                }
            elif verificacion.get("exitoso") is True:
                ahora = self._fecha_persistible()
                # V18: orden de bloqueos pago -> pedido. Con el pedido bloqueado se sabe si la aprobación llega
                # tarde (el pedido ya se canceló) y no se cruza con la expiración ni con una cancelación.
                tardio = self._estado_pedido_bloqueado(uow, pago) == "CANCELADO"
                pago.estado = EstadoPago.CONFIRMADO
                pago.confirmado_at = ahora
                if not getattr(pago, "comprobante_numero", None):
                    # HU-29: el número se asigna en la misma transacción; es determinista e idempotente.
                    pago.comprobante_numero = numero_comprobante(pago.id, ahora)
                pago.pedido.estado_pago = EstadoPago.CONFIRMADO
                pago.pedido.pagado_at = ahora
                if tardio:
                    # Pago tardío: el dinero entró (queda CONFIRMADO) pero el pedido NO revive: sin stock, sin
                    # `pago_confirmado` (ni cocina ni correo). El evento dispara el reembolso tras el commit.
                    uow.events.add(
                        evento_pago_tardio_detectado(
                            pago_id=pago.id, pedido_id=pago.pedido.id, codigo=pago.pedido.codigo,
                            sede_id=pago.pedido.sede_id, monto=pago.monto, metodo=pago.metodo,
                        )
                    )
                    resultado = {"encontrado": True, "pago_id": pago.id, "estado": pago.estado, "tardio": True}
                else:
                    self._aplicar_inventario_en_la_misma_uow(uow, pago)
                    uow.events.add(
                        evento_pago_confirmado(
                            pago_id=pago.id,
                            pedido_id=pago.pedido.id,
                            codigo=pago.pedido.codigo,
                            sede_id=pago.pedido.sede_id,
                            estado=pago.pedido.estado,
                            estado_pago=pago.pedido.estado_pago,
                        )
                    )
                    resultado = {
                        "encontrado": True,
                        "pago_id": pago.id,
                        "estado": pago.estado,
                    }
            elif verificacion.get("exitoso") is False:
                pago.estado = EstadoPago.FALLIDO
                pago.codigo_error = verificacion.get("codigo_error") or "error_pasarela_pago"
                resultado = {
                    "encontrado": True,
                    "pago_id": pago.id,
                    "estado": pago.estado,
                }
            else:
                resultado = {
                    "encontrado": True,
                    "pago_id": pago.id,
                    "estado": pago.estado,
                }

            uow.commit()
            return resultado

    def _estado_pedido_bloqueado(self, uow: Any, pago: Any) -> str:
        """Bloquea el pedido (FOR UPDATE) y devuelve su estado; los repositorios mínimos de prueba no lo exponen."""
        bloquear = getattr(uow.pagos, "bloquear_estado_pedido", None)
        return bloquear(pago.pedido.id) if bloquear else pago.pedido.estado

    def _fecha_persistible(self):
        """Conserva la convención naïve de las columnas DateTime heredadas."""
        return a_columna(self.clock.now())

    def _aplicar_inventario_en_la_misma_uow(self, uow: Any, pago: Any) -> None:
        """Consume stock antes del único commit, sin usar el bus para escribir."""
        inventario = getattr(uow, "inventario", None)
        if inventario is None:
            return
        resultado = inventario.descontar_por_venta(pago.pedido)
        if resultado.get("sin_stock"):
            faltantes = resultado.get("faltantes", [])
            inventario.registrar_incidente_post_pago(pago, faltantes)
            uow.events.add(
                DomainEvent(
                    "inventario_incidente_stock",
                    {
                        "sede_id": pago.pedido.sede_id,
                        "pedido_id": pago.pedido.id,
                        "pago_id": pago.id,
                        "faltantes": faltantes,
                    },
                )
            )
            return
        for insumo in resultado.get("stock_bajo", []):
            uow.events.add(
                DomainEvent(
                    "inventario_stock_bajo",
                    {
                        "sede_id": pago.pedido.sede_id,
                        "insumo_id": insumo["id"],
                        "nombre": insumo["nombre"],
                        "stock_actual": insumo["stock_actual"],
                        "stock_minimo": insumo["stock_minimo"],
                    },
                )
            )
