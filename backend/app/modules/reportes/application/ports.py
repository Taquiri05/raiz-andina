"""Puertos de salida de Reportes: solo lectura."""
from datetime import date
from typing import Protocol

from app.modules.reportes.domain.ventas import FilaConsultaVentas, RangoVentas


class RepositorioReportes(Protocol):
    def contar_reservas_del_dia(self, fecha: date, sede_id: int | None) -> int:
        """Reservas de `fecha` no canceladas; `sede_id` las limita a una sede (None = todas)."""

    def filas_ventas(self, rango: RangoVentas, sede_id: int | None) -> list[FilaConsultaVentas]:
        """Única consulta fuente de pagos, pedidos, detalles y sede para el rango."""


class ExportadorReportes(Protocol):
    """Genera una representación descargable de un resumen D1 ya calculado."""

    def exportar(self, datos: dict, formato: str) -> bytes:
        """Devuelve XLSX o PDF; no consulta ni modifica datos de ventas."""
