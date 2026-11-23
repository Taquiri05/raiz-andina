"""Mini paso: distintivo virtual por sede desde D1."""
from decimal import Decimal

from app.core.domain.tiempo import ahora_columna
from app.models.detalle_pedido import DetallePedido
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.models.producto_etiqueta import ProductoEtiqueta
import redis


def _venta(session, sede_id, producto, cantidad):
    ahora = ahora_columna().replace(microsecond=0)
    pedido = Pedido(
        codigo=Pedido.generar_codigo(), sede_id=sede_id, invitado_nombre="Reporte", invitado_telefono="987000000",
        modalidad="RECOJO", estado="ENTREGADO", estado_pago="CONFIRMADO", subtotal=Decimal("10.00"),
        descuento=0, costo_delivery=0, total=Decimal("10.00"), estado_cambiado_at=ahora, created_at=ahora,
    )
    session.add(pedido)
    session.flush()
    session.add(DetallePedido(pedido_id=pedido.id, producto_id=producto.id, nombre_producto=producto.nombre, cantidad=cantidad, precio_unitario=Decimal("10.00")))
    session.add(Pago(pedido_id=pedido.id, metodo="TARJETA", monto=Decimal("10.00"), estado="CONFIRMADO", confirmado_at=ahora))
    session.commit()


def _producto(carta, producto_id):
    return next(p for categoria in carta for p in categoria["platillos"] if p["id"] == producto_id)


def test_mas_vendido_es_virtual_aislado_por_sede_y_ignora_fila_historica(
    app, client, session, sede_demo, sede_otra, platillo_visible, platillo_otra_sede
):
    app.extensions["redis"].flushall()
    platillo_otra_sede.nombre = platillo_visible.nombre
    session.add(ProductoEtiqueta(producto_id=platillo_visible.id, etiqueta="MAS_VENDIDO"))
    session.commit()
    _venta(session, sede_demo.id, platillo_visible, 2)
    _venta(session, sede_otra.id, platillo_otra_sede, 99)

    propia = client.get(f"/api/categorias?sede_id={sede_demo.id}").get_json()
    ajena = client.get(f"/api/categorias?sede_id={sede_otra.id}").get_json()
    assert "MAS_VENDIDO" in _producto(propia, platillo_visible.id)["etiquetas"]
    assert "MAS_VENDIDO" in _producto(ajena, platillo_otra_sede.id)["etiquetas"]


def test_cache_una_consulta_por_sede_y_falla_abierta(client, app, sede_demo, platillo_visible, monkeypatch):
    app.extensions["redis"].flushall()

    class Consulta:
        llamadas = 0

        def productos_mas_vendidos(self, sede_id, hasta):
            self.llamadas += 1
            return (platillo_visible.id,)

    consulta = Consulta()
    monkeypatch.setitem(app.extensions, "consulta_mas_vendidos", consulta)
    primera = client.get(f"/api/categorias?sede_id={sede_demo.id}").get_json()
    segunda = client.get(f"/api/categorias?sede_id={sede_demo.id}").get_json()
    assert consulta.llamadas == 1
    assert "MAS_VENDIDO" in _producto(primera, platillo_visible.id)["etiquetas"]
    assert segunda == primera

    class RedisCaido:
        def get(self, *_args):
            raise redis.exceptions.ConnectionError()

    app.extensions["redis"] = RedisCaido()
    tercera = client.get(f"/api/categorias?sede_id={sede_demo.id}").get_json()
    assert "MAS_VENDIDO" in _producto(tercera, platillo_visible.id)["etiquetas"]
    assert consulta.llamadas == 2


def test_listado_admin_muestra_calculada_y_sin_ventas_no_marca(client, app, sede_demo, platillo_visible, monkeypatch):
    app.extensions["redis"].flushall()

    class SinVentas:
        def productos_mas_vendidos(self, sede_id, hasta):
            return ()

    monkeypatch.setitem(app.extensions, "consulta_mas_vendidos", SinVentas())
    lista = client.get(f"/api/platillos?sede_id={sede_demo.id}").get_json()
    assert "MAS_VENDIDO" not in next(p for p in lista if p["id"] == platillo_visible.id)["etiquetas"]
