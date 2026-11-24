"""Casos de uso de soporte no expuestos en producción."""
from typing import Any, Protocol


class OperacionesSoporteDesarrollo(Protocol):
    def confirmar_pago(self, pedido_id: int) -> dict[str, Any]: ...
    def obtener_ultimo_correo(self, destinatario: str) -> dict[str, Any] | None: ...
    def envejecer_pedido(self, pedido_id: int, minutos: int) -> dict[str, Any]: ...
    def ejecutar_alerta_demora(self) -> int: ...


class ServicioSoporteDesarrollo:
    """Evita que rutas dev conozcan modelos, adaptadores o eventos."""

    def __init__(self, operaciones: OperacionesSoporteDesarrollo) -> None:
        self._operaciones = operaciones

    def confirmar_pago(self, pedido_id: int) -> dict[str, Any]:
        return self._operaciones.confirmar_pago(pedido_id)

    def obtener_ultimo_correo(self, destinatario: str) -> dict[str, Any] | None:
        return self._operaciones.obtener_ultimo_correo(destinatario)

    def envejecer_pedido(self, pedido_id: int, minutos: int) -> dict[str, Any]:
        return self._operaciones.envejecer_pedido(pedido_id, minutos)

    def ejecutar_alerta_demora(self) -> int:
        return self._operaciones.ejecutar_alerta_demora()
