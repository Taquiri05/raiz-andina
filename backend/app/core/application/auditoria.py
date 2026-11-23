"""Servicio de aplicación transversal de auditoría."""
import logging
from datetime import date
from typing import Any, Protocol

from app.core.domain.auditoria import (
    ACCIONES,
    CAMPOS,
    ROLES_AUDITABLES,
    ErrorConsultaAuditoria,
    filtrar_datos,
)

logger = logging.getLogger(__name__)


class RepositorioAuditoria(Protocol):
    def rol_actor(self, usuario_id: int) -> str | None: ...
    def guardar(self, evento: dict[str, Any]) -> None: ...
    def listar(self, filtros: dict[str, Any]) -> dict[str, Any]: ...


class ServicioAuditoria:
    """Audita en modo best effort: ningún fallo revierte al caso de uso origen."""

    def __init__(self, repositorio: RepositorioAuditoria) -> None:
        self._repositorio = repositorio

    def registrar(
        self,
        usuario_id,
        sede_id,
        accion,
        entidad,
        entidad_id=None,
        datos_antes=None,
        datos_despues=None,
    ) -> None:
        try:
            if usuario_id is None or self._repositorio.rol_actor(usuario_id) not in ROLES_AUDITABLES:
                return
            if accion not in ACCIONES or entidad not in CAMPOS:
                raise ValueError("Acción o entidad de auditoría no configurada")
            if accion == "CAMBIAR_ESTADO" and (
                entidad != "pedidos" or not datos_despues or datos_despues.get("estado") != "ENTREGADO"
            ):
                return
            if accion == "LOGIN" and entidad != "usuarios":
                return
            self._repositorio.guardar(
                {
                    "usuario_id": usuario_id,
                    "sede_id": sede_id,
                    "accion": accion,
                    "entidad": entidad,
                    "entidad_id": entidad_id,
                    "datos_antes": filtrar_datos(entidad, datos_antes),
                    "datos_despues": filtrar_datos(entidad, datos_despues),
                }
            )
        except Exception as error:
            try:
                logger.error("No se pudo registrar auditoría (%s)", type(error).__name__)
            except Exception:
                pass

    def listar(self, filtros: dict[str, Any]) -> dict[str, Any]:
        normalizados: dict[str, Any] = {}
        for clave, defecto, maximo in (("page", 1, None), ("per_page", 20, 100), ("usuario_id", None, None), ("sede_id", None, None)):
            valor = filtros.get(clave, defecto)
            if valor is None:
                normalizados[clave] = None
                continue
            try:
                numero = int(valor)
                if numero < 1 or (maximo and numero > maximo):
                    raise ValueError()
            except (ValueError, TypeError):
                sufijo = f" hasta {maximo}." if maximo else "."
                raise ErrorConsultaAuditoria(f"{clave} debe ser un entero positivo{sufijo}")
            normalizados[clave] = numero
        if filtros.get("entidad"):
            normalizados["entidad"] = filtros["entidad"]
        if filtros.get("accion"):
            if filtros["accion"] not in ACCIONES:
                raise ErrorConsultaAuditoria("accion no es una acción de auditoría válida.")
            normalizados["accion"] = filtros["accion"]
        for clave in ("fecha_desde", "fecha_hasta"):
            if filtros.get(clave):
                try:
                    normalizados[clave] = date.fromisoformat(filtros[clave])
                except ValueError as error:
                    raise ErrorConsultaAuditoria(f"{clave} debe tener formato YYYY-MM-DD.") from error
        if normalizados.get("fecha_desde") and normalizados.get("fecha_hasta") and normalizados["fecha_desde"] > normalizados["fecha_hasta"]:
            raise ErrorConsultaAuditoria("fecha_desde no puede ser posterior a fecha_hasta.")
        return self._repositorio.listar(normalizados)
