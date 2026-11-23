"""Casos de uso de etiquetas (HU-13) y plato recomendado del día (HU-14).

Dependen solo de puertos. «Hoy» sale del reloj único (America/Lima). La carta cacheada lleva las etiquetas, así que se
invalida al cambiarlas; el recomendado se consulta por fecha, SIN caché, para que cambie de día sin tarea programada.
"""
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable, Protocol

from app.core.application import Clock
from app.core.domain.tiempo import a_columna
from app.modules.menu.domain.destacados import (
    platillo_no_encontrado,
    producto_inactivo,
    sede_requerida,
    validar_etiquetas,
)


class RepositorioDestacados(Protocol):
    def producto(self, producto_id: int) -> dict[str, Any] | None:
        """{'id','sede_id','nombre','activo'} o None."""

    def etiquetas_de(self, producto_id: int) -> list[str]: ...

    def reemplazar_etiquetas(self, producto_id: int, etiquetas: tuple[str, ...]) -> None:
        """Deja exactamente ese conjunto y confirma (seguro ante peticiones simultáneas)."""

    def recomendacion(self, sede_id: int, fecha: date) -> dict[str, Any] | None:
        """{'id','producto_id'} del recomendado de esa sede y fecha, o None."""

    def guardar_recomendacion(self, sede_id: int, producto_id: int, fecha: date) -> int:
        """Upsert sobre UNIQUE(sede, fecha) y confirma; devuelve el id de la fila."""

    def quitar_recomendacion(self, sede_id: int, fecha: date) -> bool: ...

    def platillo_publico(self, producto_id: int) -> dict[str, Any] | None:
        """Platillo con la forma de la carta (incluye disponibilidad y etiquetas)."""


Auditar = Callable[..., None]
InvalidarCarta = Callable[[int], None]


@dataclass(slots=True)
class GestionDestacados:
    repositorio: RepositorioDestacados
    clock: Clock
    auditar: Auditar
    invalidar_carta: InvalidarCarta

    def hoy(self) -> date:
        return a_columna(self.clock.now()).date()

    # ------------------------------------------------------------------ HU-13
    def asignar_etiquetas(self, producto_id: int, etiquetas: Any, *, sede_alcance: int | None, actor_id: int) -> dict:
        producto = self.repositorio.producto(producto_id)
        if producto is None or (sede_alcance is not None and producto["sede_id"] != sede_alcance):
            raise platillo_no_encontrado()
        nuevas = validar_etiquetas(etiquetas)
        antes = self.repositorio.etiquetas_de(producto_id)
        self.repositorio.reemplazar_etiquetas(producto_id, nuevas)
        self.invalidar_carta(producto["sede_id"])
        self.auditar(
            actor_id, producto["sede_id"], "EDITAR", "productos", producto_id,
            datos_antes={"etiquetas": antes}, datos_despues={"etiquetas": list(nuevas)},
        )
        return {"id": producto_id, "etiquetas": list(nuevas)}

    # ------------------------------------------------------------------ HU-14
    @staticmethod
    def _sede_de_trabajo(sede_alcance: int | None, sede_pedida: int | None) -> int:
        sede = sede_alcance if sede_alcance is not None else sede_pedida  # ADMIN_SEDE: la suya; SUPER_ADMIN: la indicada
        if sede is None:
            raise sede_requerida()
        return sede

    def elegir_recomendado(
        self, producto_id: Any, *, sede_alcance: int | None, sede_pedida: int | None, actor_id: int
    ) -> dict:
        sede_id = self._sede_de_trabajo(sede_alcance, sede_pedida)
        es_entero = isinstance(producto_id, int) and not isinstance(producto_id, bool)
        producto = self.repositorio.producto(producto_id) if es_entero else None
        if producto is None or producto["sede_id"] != sede_id:
            raise platillo_no_encontrado()  # otra sede o inexistente: 404 uniforme
        if not producto["activo"]:
            raise producto_inactivo()
        fecha = self.hoy()
        previo = self.repositorio.recomendacion(sede_id, fecha)
        fila_id = self.repositorio.guardar_recomendacion(sede_id, producto["id"], fecha)  # reemplaza si ya había
        self.auditar(
            actor_id, sede_id, "EDITAR" if previo else "CREAR", "recomendaciones_dia", fila_id,
            datos_antes={"producto_id": previo["producto_id"], "fecha": fecha.isoformat()} if previo else None,
            datos_despues={"id": fila_id, "sede_id": sede_id, "producto_id": producto["id"], "fecha": fecha.isoformat()},
        )
        return {"sede_id": sede_id, "fecha": fecha.isoformat(), "producto_id": producto["id"],
                "reemplazo": previo is not None}

    def quitar_recomendado(self, *, sede_alcance: int | None, sede_pedida: int | None, actor_id: int) -> dict:
        sede_id = self._sede_de_trabajo(sede_alcance, sede_pedida)
        fecha = self.hoy()
        previo = self.repositorio.recomendacion(sede_id, fecha)
        quitado = self.repositorio.quitar_recomendacion(sede_id, fecha)
        if quitado and previo:
            self.auditar(
                actor_id, sede_id, "ELIMINAR", "recomendaciones_dia", previo["id"],
                datos_antes={"id": previo["id"], "sede_id": sede_id, "producto_id": previo["producto_id"],
                             "fecha": fecha.isoformat()},
                datos_despues=None,
            )
        return {"sede_id": sede_id, "fecha": fecha.isoformat(), "quitado": quitado}

    def recomendado_de_hoy(self, sede_id: int) -> dict:
        """Público: el recomendado de hoy de la sede, o None. Agotado se muestra como «Agotado»; inactivo no se destaca."""
        fecha = self.hoy()
        fila = self.repositorio.recomendacion(sede_id, fecha)
        platillo = self.repositorio.platillo_publico(fila["producto_id"]) if fila else None
        if platillo is not None and not platillo["activo"]:
            platillo = None
        return {"fecha": fecha.isoformat(), "platillo": platillo}
