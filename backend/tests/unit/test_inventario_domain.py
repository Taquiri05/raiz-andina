from decimal import Decimal

from app.modules.inventario.domain import calcular_consumo_por_insumo, productos_sin_stock


def test_calcular_consumo_agrega_productos_repetidos():
    consumo = calcular_consumo_por_insumo(
        [(10, 2), (11, 3)],
        {10: [(1, Decimal("0.250")), (2, Decimal("1"))], 11: [(1, Decimal("0.100"))]},
    )

    assert consumo == {1: Decimal("0.800"), 2: Decimal("2")}


def test_producto_se_agota_si_un_ingrediente_no_alcanza_para_una_unidad():
    agotados = productos_sin_stock(
        {10: [(1, Decimal("0.250")), (2, Decimal("1"))], 11: [(1, Decimal("0.1"))]},
        {1: Decimal("0.25"), 2: Decimal("0.5")},
    )

    assert agotados == {10}
