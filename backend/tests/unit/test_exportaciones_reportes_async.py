"""Contratos puros del caso de uso de exportaciones largas (27c)."""
import pytest

from app.modules.reportes.application.exportaciones_async import (
    ErrorColaNoDisponible,
    ErrorSolicitudNoEncontrada,
    ServicioExportacionesAsincronas,
)


class AlmacenMemoria:
    def __init__(self):
        self.datos = {}

    def guardar(self, solicitud):
        self.datos[solicitud["id"]] = dict(solicitud)

    def obtener(self, solicitud_id):
        return self.datos.get(solicitud_id)

    def eliminar(self, solicitud_id):
        self.datos.pop(solicitud_id, None)


class ColaMemoria:
    def __init__(self, disponible=True):
        self.disponible = disponible
        self.solicitudes = []

    def encolar(self, solicitud):
        self.solicitudes.append(solicitud)
        return self.disponible


def _solicitar(servicio):
    return servicio.solicitar(
        usuario_id=9, sede_id=None, desde="2026-09-01", hasta="2026-10-15",
        formato="xlsx", incluir_sedes=True,
    )


def test_solicitud_larga_se_encola_y_omite_dueno_y_archivo_del_estado_publico():
    almacen, cola = AlmacenMemoria(), ColaMemoria()
    resultado = _solicitar(ServicioExportacionesAsincronas(almacen, cola))
    assert resultado["estado"] == "PENDIENTE" and set(resultado) == {"id", "estado", "formato", "mensaje"}
    assert cola.solicitudes[0]["usuario_id"] == 9


def test_otra_persona_no_puede_consultar_ni_descargar_una_solicitud():
    almacen = AlmacenMemoria()
    servicio = ServicioExportacionesAsincronas(almacen, ColaMemoria())
    solicitud = _solicitar(servicio)
    with pytest.raises(ErrorSolicitudNoEncontrada):
        servicio.estado(solicitud["id"], usuario_id=10)
    with pytest.raises(ErrorSolicitudNoEncontrada):
        servicio.descarga(solicitud["id"], usuario_id=10)


def test_si_no_hay_cola_no_queda_estado_huerfano():
    almacen = AlmacenMemoria()
    with pytest.raises(ErrorColaNoDisponible):
        _solicitar(ServicioExportacionesAsincronas(almacen, ColaMemoria(disponible=False)))
    assert almacen.datos == {}
