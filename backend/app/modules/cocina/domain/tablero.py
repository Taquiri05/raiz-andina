"""Proyección segura y reglas de operación del KDS."""
from typing import Any

ROLES_KDS = frozenset(("COCINA", "ADMIN_SEDE", "SUPER_ADMIN"))
ESTADOS_KDS = frozenset(("RECIBIDO", "EN_PREPARACION", "LISTO"))
_CAMPOS_PEDIDO = ("id", "codigo", "sede_id", "estado", "modalidad", "tiempo_transcurrido_min", "minutos_en_estado", "cliente_nombre_corto")
_CAMPOS_ITEM = ("nombre_producto", "cantidad", "nota")


class ErrorCocina(Exception):
    def __init__(self, mensaje: str, status_code: int = 400) -> None:
        self.mensaje = mensaje
        self.status_code = status_code
        super().__init__(mensaje)


def proyectar_pedido_kds(pedido: dict[str, Any]) -> dict[str, Any]:
    """Lista blanca: nunca deja cruzar precios, total ni datos de pago al KDS."""
    resultado = {campo: pedido.get(campo) for campo in _CAMPOS_PEDIDO}
    if pedido.get("mesa_numero") is not None:
        # Solo los pedidos en mesa llevan número de mesa (RF-KDS-02, ADR-13).
        resultado["mesa_numero"] = pedido["mesa_numero"]
    resultado["items"] = [
        {campo: item.get(campo) for campo in _CAMPOS_ITEM}
        for item in pedido.get("items", [])
    ]
    return resultado


def validar_actor_kds(rol: str | None) -> None:
    if rol not in ROLES_KDS:
        raise ErrorCocina("Acceso denegado", 403)


def validar_avance_cocina(rol: str | None, nuevo_estado: str) -> None:
    validar_actor_kds(rol)
    if rol == "COCINA" and nuevo_estado == "ENTREGADO":
        raise ErrorCocina(
            "Cocina no puede marcar un pedido como entregado; lo registra el administrador de sede (RF-KDS-06).",
            403,
        )
