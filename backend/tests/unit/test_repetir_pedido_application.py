"""Repetir un pedido (HU-23, RF-PED-09): reglas de dominio y caso de uso con dobles de los puertos."""
from decimal import Decimal

import pytest

from app.modules.pedidos.application.repetir import RepetirPedido
from app.modules.pedidos.domain.errores import ErrorPedidos
from app.modules.pedidos.domain.repetir import (
    AGOTADO,
    DESACTIVADO,
    NO_EXISTE,
    OTRA_SEDE,
    clasificar_motivo,
)

SEDE = 1


def _producto(**cambios):
    base = {
        "sede_id": SEDE, "nombre": "Pachamanca", "precio": Decimal("38.50"),
        "activo": True, "agotado_manual": False, "agotado_auto": False,
    }
    base.update(cambios)
    return base


def _detalle(producto_id, cantidad=2, nota=None, precio="38.50", nombre="Pachamanca original"):
    return {
        "producto_id": producto_id, "nombre_producto": nombre,
        "cantidad": cantidad, "nota": nota, "precio_unitario": Decimal(precio),
    }


class PedidosFalso:
    def __init__(self, detalles, activa=True, existe=True):
        self.detalles, self.activa, self.existe = detalles, activa, existe

    def obtener_para_repetir(self, pedido_id, usuario_id):
        if not self.existe:
            return None
        return {"sede": {"id": SEDE, "nombre": "Sede Centro", "activa": self.activa}, "detalles": self.detalles}


class MenuFalso:
    """Cuenta las consultas: el caso de uso debe hacer UNA sola, sin N+1."""

    def __init__(self, productos):
        self.productos = productos
        self.llamadas = []

    def consultar_productos(self, ids):
        self.llamadas.append(list(ids))
        return {i: self.productos[i] for i in ids if i in self.productos}


def _ejecutar(detalles, productos, **kw):
    menu = MenuFalso(productos)
    resultado = RepetirPedido(PedidosFalso(detalles, **kw), menu).ejecutar(10, 7)
    return resultado, menu


def test_todos_disponibles_conserva_cantidad_y_nota_originales():
    resultado, _ = _ejecutar(
        [_detalle(1, cantidad=3, nota="sin ají"), _detalle(2, cantidad=1)],
        {1: _producto(nombre="Pachamanca"), 2: _producto(nombre="Cuy")},
    )
    assert resultado["sede"] == {"id": SEDE, "nombre": "Sede Centro"}
    assert resultado["items_no_disponibles"] == []
    uno, dos = resultado["items_agregables"]
    assert (uno["cantidad"], uno["nota"]) == (3, "sin ají")
    assert (dos["cantidad"], dos["nota"]) == (1, None)
    assert uno["nombre"] == "Pachamanca"  # nombre actual, no el congelado


@pytest.mark.parametrize(
    "producto, motivo",
    [
        (_producto(agotado_manual=True), AGOTADO),
        (_producto(agotado_auto=True), AGOTADO),
        (_producto(activo=False), DESACTIVADO),
        (_producto(sede_id=99), OTRA_SEDE),
        (None, NO_EXISTE),
    ],
)
def test_un_caso_por_motivo_usa_el_nombre_del_pedido_original(producto, motivo):
    productos = {} if producto is None else {1: producto}
    resultado, _ = _ejecutar([_detalle(1, nombre="Nombre del pedido original")], productos)
    assert resultado["items_agregables"] == []
    assert resultado["items_no_disponibles"] == [
        {"producto_id": 1, "nombre": "Nombre del pedido original", "motivo": motivo}
    ]


def test_precedencia_entre_motivos():
    todo_a_la_vez = _producto(sede_id=99, activo=False, agotado_manual=True, agotado_auto=True)
    assert clasificar_motivo(None, SEDE) == NO_EXISTE
    assert clasificar_motivo(todo_a_la_vez, SEDE) == OTRA_SEDE
    assert clasificar_motivo(_producto(activo=False, agotado_manual=True), SEDE) == DESACTIVADO
    assert clasificar_motivo(_producto(agotado_manual=True, agotado_auto=True), SEDE) == AGOTADO
    assert clasificar_motivo(_producto(), SEDE) is None


def test_todos_no_disponibles():
    resultado, _ = _ejecutar(
        [_detalle(1), _detalle(2), _detalle(3)],
        {1: _producto(activo=False), 2: _producto(agotado_manual=True)},
    )
    assert resultado["items_agregables"] == []
    assert [i["motivo"] for i in resultado["items_no_disponibles"]] == [DESACTIVADO, AGOTADO, NO_EXISTE]


def test_expone_precio_original_y_actual_cambiado_e_igual():
    resultado, _ = _ejecutar(
        [_detalle(1, precio="38.50"), _detalle(2, precio="20.00")],
        {1: _producto(precio=Decimal("42.00")), 2: _producto(precio=Decimal("20.00"))},
    )
    cambiado, igual = resultado["items_agregables"]
    assert (cambiado["precio_original"], cambiado["precio_actual"]) == (Decimal("38.50"), Decimal("42.00"))
    assert igual["precio_original"] == igual["precio_actual"] == Decimal("20.00")


def test_la_linea_agregable_lleva_la_imagen_actual_o_none():
    resultado, _ = _ejecutar(
        [_detalle(1), _detalle(2)],
        {1: _producto(imagen_url="https://cdn.ejemplo/pachamanca.jpg"), 2: _producto()},  # 2 no define imagen
    )
    con_imagen, sin_imagen = resultado["items_agregables"]
    assert con_imagen["imagen_url"] == "https://cdn.ejemplo/pachamanca.jpg"
    assert sin_imagen["imagen_url"] is None


def test_los_no_disponibles_no_llevan_imagen():
    resultado, _ = _ejecutar([_detalle(1)], {1: _producto(activo=False, imagen_url="https://cdn.ejemplo/x.jpg")})
    assert set(resultado["items_no_disponibles"][0]) == {"producto_id", "nombre", "motivo"}


def test_la_cantidad_nunca_se_limita_por_stock():
    resultado, _ = _ejecutar([_detalle(1, cantidad=99)], {1: _producto()})
    assert resultado["items_agregables"][0]["cantidad"] == 99


def test_una_sola_consulta_a_menu_aunque_haya_varios_productos_y_repetidos():
    detalles = [_detalle(i) for i in (1, 2, 3, 4)] + [_detalle(1)]
    productos = {i: _producto() for i in (1, 2, 3, 4)}
    _, menu = _ejecutar(detalles, productos)
    assert menu.llamadas == [[1, 2, 3, 4]]  # una llamada, ids sin repetidos


def test_sede_desactivada_responde_409_sin_consultar_productos():
    menu = MenuFalso({1: _producto()})
    with pytest.raises(ErrorPedidos) as error:
        RepetirPedido(PedidosFalso([_detalle(1)], activa=False), menu).ejecutar(10, 7)
    assert (error.value.status_code, error.value.codigo) == (409, "SEDE_INACTIVA")
    assert menu.llamadas == []


def test_pedido_inexistente_ajeno_o_en_mesa_es_el_mismo_404():
    with pytest.raises(ErrorPedidos) as error:
        RepetirPedido(PedidosFalso([], existe=False), MenuFalso({})).ejecutar(10, 7)
    assert (error.value.status_code, error.value.codigo) == (404, None)
