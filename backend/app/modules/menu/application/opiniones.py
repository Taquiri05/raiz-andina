"""Casos de uso de favoritos (HU-15) y calificaciones (HU-16, RN-14). Dependen solo de puertos.

Favoritos: PUT/DELETE idempotentes, solo para el CLIENTE con sesión; la carta cacheada NO los incluye (son por usuario).
Calificaciones: una por usuario y producto (upsert); solo quien tiene un pedido ENTREGADO suyo con ese producto y con
el pago NO reembolsado. El promedio sale de un GROUP BY al armar la carta; al calificar se invalida la caché de la sede.
"""
from dataclasses import dataclass
from typing import Any, Callable, Protocol

from app.core.application import Clock
from app.core.domain.tiempo import a_columna
from app.modules.menu.domain.destacados import (
    calificacion_no_permitida,
    platillo_no_encontrado,
    sede_requerida,
    validar_estrellas,
)


class RepositorioOpiniones(Protocol):
    def producto(self, producto_id: int) -> dict[str, Any] | None:
        """{'id','sede_id','nombre','activo'} o None."""

    def marcar_favorito(self, usuario_id: int, producto_id: int) -> None:
        """Idempotente (un segundo PUT, o dos simultáneos, no falla ni duplica) y confirma."""

    def quitar_favorito(self, usuario_id: int, producto_id: int) -> None:
        """Idempotente y confirma."""

    def favoritos_de(self, usuario_id: int, sede_id: int) -> list[dict[str, Any]]:
        """Platillos favoritos ACTIVOS de la sede, con su disponibilidad actual."""

    def puede_calificar(self, usuario_id: int, producto_id: int) -> bool:
        """Pedido ENTREGADO del usuario con ese producto y pago no reembolsado (RN-14)."""

    def guardar_calificacion(self, usuario_id: int, producto_id: int, estrellas: int) -> None:
        """Upsert sobre UNIQUE(usuario, producto) y confirma."""

    def resumen(self, producto_id: int) -> tuple[float, int]: ...

    def mis_calificaciones(self, usuario_id: int, sede_id: int) -> dict[str, Any]:
        """{'calificables': [ids], 'mias': {id: estrellas}} de los productos de la sede."""


@dataclass(slots=True)
class GestionOpiniones:
    repositorio: RepositorioOpiniones
    clock: Clock
    invalidar_carta: Callable[[int], None]

    def _producto_o_404(self, producto_id: int) -> dict[str, Any]:
        producto = self.repositorio.producto(producto_id)
        if producto is None:
            raise platillo_no_encontrado()
        return producto

    # ------------------------------------------------------------------ HU-15
    def marcar_favorito(self, usuario_id: int, producto_id: int) -> dict:
        self._producto_o_404(producto_id)
        self.repositorio.marcar_favorito(usuario_id, producto_id)
        return {"producto_id": producto_id, "favorito": True}

    def quitar_favorito(self, usuario_id: int, producto_id: int) -> dict:
        self._producto_o_404(producto_id)
        self.repositorio.quitar_favorito(usuario_id, producto_id)
        return {"producto_id": producto_id, "favorito": False}

    def listar_favoritos(self, usuario_id: int, sede_id: int | None) -> list[dict]:
        if sede_id is None:
            raise sede_requerida()
        return self.repositorio.favoritos_de(usuario_id, sede_id)

    # ------------------------------------------------------------------ HU-16
    def calificar(self, usuario_id: int, producto_id: int, estrellas: Any) -> dict:
        producto = self._producto_o_404(producto_id)
        valor = validar_estrellas(estrellas)
        if not self.repositorio.puede_calificar(usuario_id, producto_id):
            raise calificacion_no_permitida()
        self.repositorio.guardar_calificacion(usuario_id, producto_id, valor)
        self.invalidar_carta(producto["sede_id"])
        promedio, total = self.repositorio.resumen(producto_id)
        return {"producto_id": producto_id, "estrellas": valor, "promedio": promedio, "total": total}

    def mis_calificaciones(self, usuario_id: int, sede_id: int | None) -> dict:
        if sede_id is None:
            raise sede_requerida()
        return self.repositorio.mis_calificaciones(usuario_id, sede_id)

    def ahora(self):
        return a_columna(self.clock.now())
