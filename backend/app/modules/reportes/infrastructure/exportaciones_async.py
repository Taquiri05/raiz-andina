"""Adaptadores Redis/RQ para exportaciones largas de Reportes."""
from __future__ import annotations

import base64
import json
import logging
import os
from threading import Thread
from typing import Any

from app.core.auditoria import crear_servicio_auditoria
from app.extensions import get_redis, socketio
from app.modules.notificaciones.domain.salas import sala_usuario

TAREA_EXPORTACION = "app.modules.reportes.infrastructure.exportaciones_async.ejecutar_exportacion_larga"
TTL_RESULTADO_S = 60 * 60
PREFIJO = "reportes:exportacion:"
logger = logging.getLogger(__name__)


class AlmacenExportacionesRedis:
    """Estado y contenido codificado en Redis; ambos expiran en una hora."""

    def __init__(self, redis_cliente=None) -> None:
        self._redis = redis_cliente or get_redis()

    @staticmethod
    def _clave(solicitud_id: str) -> str:
        return f"{PREFIJO}{solicitud_id}"

    def guardar(self, solicitud: dict[str, Any]) -> None:
        self._redis.set(self._clave(solicitud["id"]), json.dumps(solicitud), ex=TTL_RESULTADO_S)

    def obtener(self, solicitud_id: str) -> dict[str, Any] | None:
        valor = self._redis.get(self._clave(solicitud_id))
        if valor is None:
            return None
        if isinstance(valor, bytes):
            valor = valor.decode("utf-8")
        return json.loads(valor)

    def eliminar(self, solicitud_id: str) -> None:
        self._redis.delete(self._clave(solicitud_id))


class EncoladorExportacionesRq:
    """Encola en Redis real y falla explícitamente si RQ no está disponible."""

    def __init__(self, redis_url: str) -> None:
        self._redis_url = redis_url

    def encolar(self, solicitud: dict[str, Any]) -> bool:
        try:
            import redis
            from rq import Queue

            conexion = redis.from_url(self._redis_url, socket_connect_timeout=1, socket_timeout=1)
            conexion.ping()
            Queue("default", connection=conexion).enqueue(
                TAREA_EXPORTACION,
                solicitud,
                job_id=f"reporte-{solicitud['id']}",
                result_ttl=0,
                failure_ttl=TTL_RESULTADO_S,
            )
            return True
        except Exception:  # noqa: BLE001 - la ruta traduce a COLA_NO_DISPONIBLE
            logger.exception("No se pudo encolar la exportación de reportes.")
            return False


class EncoladorExportacionesFakeRq:
    """RQ sobre fakeredis para E2E; ejecuta el trabajo en un hilo del mismo proceso.

    fakeredis es deliberadamente por proceso, por lo que un `worker.py` separado
    no vería ni la cola ni el resultado de la app E2E. El job se registra primero
    en una `Queue` RQ y se ejecuta después en un hilo con el mismo contexto Flask.
    """

    def __init__(self, app) -> None:
        self._app = app

    def encolar(self, solicitud: dict[str, Any]) -> bool:
        try:
            from rq import Queue

            Queue("default", connection=self._app.extensions["redis"]).enqueue(
                TAREA_EXPORTACION,
                solicitud,
                job_id=f"reporte-{solicitud['id']}",
                result_ttl=0,
                failure_ttl=TTL_RESULTADO_S,
            )
            # SQLite en memoria no puede compartirse con el hilo de pytest; el
            # trabajo sigue siendo un Job RQ y se procesa de inmediato solo en
            # ese entorno. E2E mantiene el hilo para mostrar el estado real.
            if self._app.config.get("TESTING"):
                self._ejecutar(solicitud)
            else:
                Thread(target=self._ejecutar, args=(solicitud,), daemon=True).start()
            return True
        except Exception:  # noqa: BLE001
            logger.exception("No se pudo encolar la exportación E2E de reportes.")
            return False

    def _ejecutar(self, solicitud: dict[str, Any]) -> None:
        with self._app.app_context():
            _procesar_solicitud(solicitud)


def _actualizar(solicitud: dict[str, Any], **cambios) -> dict[str, Any]:
    actualizada = {**solicitud, **cambios}
    AlmacenExportacionesRedis().guardar(actualizada)
    return actualizada


def _avisar(solicitud: dict[str, Any]) -> None:
    socketio.emit(
        "reporte_exportacion_actualizado",
        {"id": solicitud["id"], "estado": solicitud["estado"]},
        room=sala_usuario(solicitud["usuario_id"]),
    )


def _procesar_solicitud(solicitud: dict[str, Any]) -> None:
    try:
        # Diferida: este adaptador también lo importa el composition root.
        from app.modules.reportes.bootstrap import crear_servicio_reportes

        contenido = crear_servicio_reportes().exportar_ventas(
            desde=solicitud["desde"],
            hasta=solicitud["hasta"],
            sede_id=solicitud["sede_id"],
            incluir_sedes=bool(solicitud["incluir_sedes"]),
            formato=solicitud["formato"],
        )
        lista = _actualizar(
            solicitud,
            estado="LISTO",
            contenido=base64.b64encode(contenido).decode("ascii"),
        )
        crear_servicio_auditoria().registrar(
            usuario_id=solicitud["usuario_id"],
            sede_id=solicitud["sede_id"],
            accion="EXPORTAR",
            entidad="reportes",
            datos_despues={
                "sede_id": solicitud["sede_id"],
                "fecha_desde": solicitud["desde"],
                "fecha_hasta": solicitud["hasta"],
                "formato": solicitud["formato"].upper(),
                "modo": "CONSOLIDADO" if solicitud["sede_id"] is None else "SEDE",
            },
        )
        _avisar(lista)
    except Exception:  # noqa: BLE001 - no filtra detalles internos al navegador
        logger.exception("Falló la exportación asíncrona de reportes.")
        fallo = _actualizar(solicitud, estado="ERROR", mensaje="No se pudo generar el reporte.")
        _avisar(fallo)


def ejecutar_exportacion_larga(solicitud: dict[str, Any]) -> None:
    """Entrada del worker RQ; construye su propia app igual que los jobs existentes."""
    from app import create_app

    app = create_app(os.getenv("FLASK_ENV", "development"))
    with app.app_context():
        _procesar_solicitud(solicitud)
