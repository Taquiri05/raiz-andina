"""Caso de uso de Menú para el distintivo virtual, sin ORM ni Redis real."""
from datetime import datetime, timezone

from app.modules.menu.application.mas_vendidos import DestacadosMasVendidos


class Reloj:
    def now(self):
        return datetime(2026, 11, 12, 15, tzinfo=timezone.utc)


class Cache:
    def obtener_mas_vendidos(self, sede_id, fecha_corte, cargar):
        return cargar(sede_id)


class Consulta:
    def __init__(self, ranking):
        self.ranking = ranking

    def productos_mas_vendidos(self, sede_id, hasta):
        return self.ranking


def test_mezcla_etiquetas_ignora_historica_y_salta_producto_inactivo():
    servicio = DestacadosMasVendidos(Consulta((1, 2)), Cache(), Reloj())
    productos = [
        {"id": 1, "activo": False, "etiquetas": ["MAS_VENDIDO", "NUEVO"]},
        {"id": 2, "activo": True, "etiquetas": ["PICANTE"]},
    ]
    assert servicio.aplicar(1, productos) == [
        {"id": 1, "activo": False, "etiquetas": ["NUEVO"]},
        {"id": 2, "activo": True, "etiquetas": ["MAS_VENDIDO", "PICANTE"]},
    ]


def test_sin_ventas_validas_no_agrega_distintivo():
    servicio = DestacadosMasVendidos(Consulta(()), Cache(), Reloj())
    productos = [{"id": 1, "activo": True, "etiquetas": ["MAS_VENDIDO", "NUEVO"]}]
    assert servicio.aplicar(1, productos)[0]["etiquetas"] == ["NUEVO"]
