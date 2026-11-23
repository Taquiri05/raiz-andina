"""Suscriptores de eventos de dominio de otros módulos (siempre posteriores al commit).

Fidelización no importa Pedidos ni Atención en mesa: solo escucha sus eventos y
consulta el pedido por un puerto. Cada reacción es idempotente (ESC-13); un
fallo aquí lo aísla el bus y nunca afecta la operación que originó el evento.
"""
from app.core.events import subscribe
from app.modules.fidelizacion.bootstrap import crear_servicio_fidelizacion


def _pedido_estado_cambiado(datos: dict) -> None:
    servicio = crear_servicio_fidelizacion()
    if datos.get("estado") == "ENTREGADO":
        servicio.acreditar_pedido_entregado(datos["pedido_id"])
    elif datos.get("estado") == "CANCELADO":
        servicio.devolver_cupon_de_pedido(datos["pedido_id"])


def _pedido_vencido_cancelado(datos: dict) -> None:
    crear_servicio_fidelizacion().devolver_cupon_de_pedido(datos["pedido_id"])


def _cuenta_cerrada(datos: dict) -> None:
    crear_servicio_fidelizacion().acreditar_cuenta_cerrada(
        list(datos.get("pedido_ids", [])), datos.get("usuario_id")
    )


def _pago_reembolsado(datos: dict) -> None:
    """RF-PAG-06: reembolso (Paso 21) o devolución manual de un pedido ENTREGADO (V18c). Idempotente; no-op si no hubo puntos."""
    crear_servicio_fidelizacion().revertir_por_reembolso(datos["pedido_id"])


def registrar_eventos() -> None:
    # Funciones de módulo estables: el bus evita registrarlas dos veces.
    subscribe("pedido_estado_cambiado", _pedido_estado_cambiado)
    subscribe("pedido_vencido_cancelado", _pedido_vencido_cancelado)
    subscribe("cuenta_cerrada", _cuenta_cerrada)
    subscribe("pago_reembolsado", _pago_reembolsado)
