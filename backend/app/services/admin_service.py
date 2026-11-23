"""Fachada compatible del panel de administración.

El dashboard pertenece al módulo Reportes (``app.modules.reportes``) y la
configuración y los parámetros, a Sedes. Se conserva este nombre para los
imports y pruebas heredados; ya no accede a modelos ni a la base de datos.
"""
from typing import Optional

from app.modules.reportes.bootstrap import crear_servicio_reportes
from app.services import sede_service


def obtener_dashboard(sede_id: Optional[int] = None) -> dict:
    """Métricas del día (RF-21): delega en el caso de uso de Reportes."""
    return crear_servicio_reportes().dashboard_del_dia(sede_id=sede_id)


def obtener_configuracion(sede_id: Optional[int] = None) -> dict:
    """Fachada compatible: configuración ahora pertenece a Sedes."""
    return sede_service.obtener_configuracion(sede_id=sede_id)


def actualizar_configuracion(datos, sede_id: Optional[int] = None) -> None:
    """Fachada compatible: configuración ahora pertenece a Sedes."""
    return sede_service.actualizar_configuracion(datos, sede_id=sede_id)


def listar_parametros() -> list[dict]:
    """Fachada compatible: parámetros ahora pertenecen a Sedes."""
    return sede_service.listar_parametros()


def actualizar_parametro(parametro_id: int, valor, actor_id=None) -> dict:
    """Fachada compatible: parámetros ahora pertenecen a Sedes."""
    return sede_service.actualizar_parametro(parametro_id, valor, actor_id=actor_id)
