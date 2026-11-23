"""Reglas D1/D2 y rangos de HU-49, sin Flask ni base de datos."""
from datetime import date, datetime
from decimal import Decimal

import pytest

from app.modules.reportes.domain.ventas import (
    ErrorRangoVentas,
    FilaConsultaVentas,
    RangoVentas,
    productos_mas_vendidos_por_unidades,
    rango_ventas,
    resumir_ventas,
)


def fila(
    *, pedido_id, pago_id, estado_pago="CONFIRMADO", estado_pedido="ENTREGADO", monto="100.00",
    confirmado="2026-11-01T10:00:00", reembolsado=None, por_devolver=None, metodo="TARJETA",
    detalle_id=1, producto_id=1, nombre="Producto", cantidad=2, precio="40.00", sede_id=1,
):
    convertir = lambda valor: datetime.fromisoformat(valor) if valor else None
    return FilaConsultaVentas(
        pedido_id=pedido_id, pedido_estado=estado_pedido,
        pedido_estado_cambiado_at=datetime(2026, 11, 3, 9), sede_id=sede_id,
        sede_nombre=f"Sede {sede_id}", sede_activa=sede_id != 3,
        pago_id=pago_id, pago_estado=estado_pago, pago_metodo=metodo,
        pago_monto=Decimal(monto), pago_confirmado_at=convertir(confirmado),
        pago_reembolsado_at=convertir(reembolsado), pago_por_devolver_alertado_at=convertir(por_devolver),
        detalle_id=detalle_id, producto_id=producto_id, producto_nombre=nombre,
        producto_cantidad=cantidad, producto_precio_unitario=Decimal(precio),
    )


def test_varios_pagos_d1_y_d2_siguen_la_regla_acordada():
    rango = RangoVentas(date(2026, 11, 1), date(2026, 11, 3))
    filas = [
        fila(pedido_id=1, pago_id=10, monto="100.00", confirmado="2026-11-01T23:50:00", detalle_id=1),
        # El segundo pago suma dinero por su fecha/método, no otra venta ni producto.
        fila(pedido_id=1, pago_id=11, monto="15.00", metodo="YAPE", confirmado="2026-11-02T00:10:00", detalle_id=1),
        fila(pedido_id=2, pago_id=20, estado_pago="REEMBOLSADO", monto="20.00", reembolsado="2026-11-03T04:59:00"),
        fila(pedido_id=3, pago_id=30, estado_pedido="CANCELADO", monto="30.00", por_devolver="2026-11-03T05:00:00"),
        fila(pedido_id=4, pago_id=40, estado_pago="PENDIENTE", monto="40.00"),
    ]
    datos = resumir_ventas(filas, rango)

    assert datos["resumen"] == {
        "ventas_netas": "115.00", "cantidad_ventas": 1, "ticket_promedio": "115.00",
        "reembolsos": {"cantidad": 1, "monto": "20.00"}, "cancelados": {"cantidad": 1},
    }
    assert datos["por_dia"] == [
        {"fecha": "2026-11-01", "cantidad": 1, "monto": "100.00"},
        {"fecha": "2026-11-02", "cantidad": 0, "monto": "15.00"},
        {"fecha": "2026-11-03", "cantidad": 0, "monto": "0.00"},
    ]
    assert datos["por_metodo"] == [
        {"metodo": "TARJETA", "cantidad": 1, "monto": "100.00", "porcentaje": 87.0},
        {"metodo": "YAPE", "cantidad": 0, "monto": "15.00", "porcentaje": 13.0},
    ]
    assert datos["por_producto"] == [
        {"producto_id": 1, "nombre": "Producto", "unidades": 2, "subtotal": "80.00", "porcentaje": 100.0}
    ]


def test_dias_en_cero_y_dinero_serializado_siempre_como_texto_decimal():
    datos = resumir_ventas([], RangoVentas(date(2026, 11, 1), date(2026, 11, 2)))
    assert datos["por_dia"] == [
        {"fecha": "2026-11-01", "cantidad": 0, "monto": "0.00"},
        {"fecha": "2026-11-02", "cantidad": 0, "monto": "0.00"},
    ]
    assert datos["resumen"]["ventas_netas"] == "0.00"


def test_consolidado_agrupa_productos_de_sedes_distintas_por_nombre():
    rango = RangoVentas(date(2026, 11, 1), date(2026, 11, 1))
    filas = [
        fila(pedido_id=1, pago_id=10, producto_id=1, nombre="Puca Picante", sede_id=1),
        fila(
            pedido_id=2, pago_id=20, producto_id=2, nombre="Puca Picante", sede_id=2,
            cantidad=3, precio="20.00",
        ),
    ]

    consolidado = resumir_ventas(filas, rango, agrupar_productos_por_nombre=True)
    sede = resumir_ventas(filas, rango)

    assert consolidado["por_producto"] == [
        {"producto_id": None, "nombre": "Puca Picante", "unidades": 5, "subtotal": "140.00", "porcentaje": 100.0}
    ]
    assert [fila["producto_id"] for fila in sede["por_producto"]] == [1, 2]


def test_validacion_de_rango_y_por_defecto_de_30_dias():
    assert rango_ventas(None, None, date(2026, 11, 30)) == RangoVentas(date(2026, 11, 1), date(2026, 11, 30))
    with pytest.raises(ErrorRangoVentas, match="juntos") as incompleto:
        rango_ventas("2026-11-01", None, date.today())
    assert incompleto.value.codigo == "RANGO_INCOMPLETO"
    with pytest.raises(ErrorRangoVentas) as invertido:
        rango_ventas("2026-11-02", "2026-11-01", date.today())
    assert invertido.value.codigo == "RANGO_INVERTIDO"
    with pytest.raises(ErrorRangoVentas) as excesivo:
        rango_ventas("2025-01-01", "2026-01-02", date.today())
    assert excesivo.value.codigo == "RANGO_MAXIMO_EXCEDIDO"
    with pytest.raises(ErrorRangoVentas) as invalido:
        rango_ventas("01-11-2026", "2026-11-02", date.today())
    assert invalido.value.codigo == "FECHA_INVALIDA"


def test_top_por_unidades_reutiliza_d1_y_desempata_por_producto_id():
    rango = RangoVentas(date(2026, 11, 1), date(2026, 11, 30))
    filas = [
        fila(pedido_id=1, pago_id=1, producto_id=10, nombre="Diez", cantidad=5, detalle_id=1),
        fila(pedido_id=2, pago_id=2, producto_id=2, nombre="Dos", cantidad=5, detalle_id=2),
        # Reembolsado, por devolver, cancelado y pendiente no cuentan en D1.
        fila(pedido_id=3, pago_id=3, producto_id=99, cantidad=100, detalle_id=3, estado_pago="REEMBOLSADO", reembolsado="2026-11-02T10:00:00"),
        fila(pedido_id=4, pago_id=4, producto_id=98, cantidad=100, detalle_id=4, por_devolver="2026-11-02T10:00:00"),
        fila(pedido_id=5, pago_id=5, producto_id=97, cantidad=100, detalle_id=5, estado_pedido="CANCELADO"),
        fila(pedido_id=6, pago_id=6, producto_id=96, cantidad=100, detalle_id=6, estado_pago="PENDIENTE"),
        # Segundo pago válido del mismo pedido no duplica sus detalles.
        fila(pedido_id=1, pago_id=7, producto_id=10, nombre="Diez", cantidad=5, detalle_id=1, confirmado="2026-11-02T10:00:00"),
    ]
    assert [fila["producto_id"] for fila in productos_mas_vendidos_por_unidades(filas, rango)] == [2, 10]
