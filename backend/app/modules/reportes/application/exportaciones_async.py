"""Caso de uso de exportaciones de rango largo (HU-50, Paso 27c)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol
from uuid import uuid4


MAX_DIAS_EXPORTACION_INMEDIATA = 31


class ErrorColaNoDisponible(RuntimeError):
    mensaje = "La cola de reportes no está disponible. Intente nuevamente en unos minutos."
    codigo = "COLA_NO_DISPONIBLE"


class ErrorSolicitudNoEncontrada(LookupError):
    mensaje = "El reporte no existe o ya expiró."
    codigo = "REPORTE_EXPIRADO"


class ErrorReporteNoListo(RuntimeError):
    mensaje = "El reporte todavía se está generando."
    codigo = "REPORTE_GENERANDO"


class AlmacenSolicitudesExportacion(Protocol):
    def guardar(self, solicitud: dict[str, Any]) -> None: ...
    def obtener(self, solicitud_id: str) -> dict[str, Any] | None: ...
    def eliminar(self, solicitud_id: str) -> None: ...


class EncoladorExportaciones(Protocol):
    def encolar(self, solicitud: dict[str, Any]) -> bool: ...


@dataclass(slots=True)
class ServicioExportacionesAsincronas:
    """Coordina estado y autorización; la generación vive en el worker RQ."""

    almacen: AlmacenSolicitudesExportacion
    encolador: EncoladorExportaciones

    def solicitar(
        self,
        *,
        usuario_id: int,
        sede_id: int | None,
        desde: str,
        hasta: str,
        formato: str,
        incluir_sedes: bool,
    ) -> dict[str, Any]:
        solicitud = {
            "id": str(uuid4()),
            "usuario_id": usuario_id,
            "sede_id": sede_id,
            "desde": desde,
            "hasta": hasta,
            "formato": formato,
            "incluir_sedes": incluir_sedes,
            "estado": "PENDIENTE",
        }
        self.almacen.guardar(solicitud)
        if not self.encolador.encolar(solicitud):
            self.almacen.eliminar(solicitud["id"])
            raise ErrorColaNoDisponible()
        return self._publica(solicitud)

    def estado(self, solicitud_id: str, usuario_id: int) -> dict[str, Any]:
        solicitud = self._propia(solicitud_id, usuario_id)
        return self._publica(solicitud)

    def descarga(self, solicitud_id: str, usuario_id: int) -> dict[str, Any]:
        solicitud = self._propia(solicitud_id, usuario_id)
        if solicitud.get("estado") != "LISTO" or not solicitud.get("contenido"):
            raise ErrorReporteNoListo()
        return solicitud

    def _propia(self, solicitud_id: str, usuario_id: int) -> dict[str, Any]:
        solicitud = self.almacen.obtener(solicitud_id)
        # Una respuesta idéntica evita revelar que otro usuario tiene una solicitud activa.
        if solicitud is None or solicitud.get("usuario_id") != usuario_id:
            raise ErrorSolicitudNoEncontrada()
        return solicitud

    @staticmethod
    def _publica(solicitud: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": solicitud["id"],
            "estado": solicitud["estado"],
            "formato": solicitud["formato"],
            "mensaje": solicitud.get("mensaje"),
        }
