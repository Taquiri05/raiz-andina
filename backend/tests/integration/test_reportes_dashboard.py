"""Dashboard del día contra la base real: equivalencia con el servicio heredado y casos límite."""
from datetime import timedelta
from decimal import Decimal

import pytest

from app.core.domain.tiempo import ahora_columna
from app.models.detalle_pedido import DetallePedido
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.models.reserva import Reserva
from app.modules.reportes.bootstrap import crear_servicio_reportes
from app.services.admin_service import obtener_dashboard as dashboard_heredado


def _pedido(session, sede_id, producto_id, *, estado="LISTO", total="40.00", cantidad=1, dias=0, codigo=None, pago="CONFIRMADO"):
    fecha = ahora_columna() - timedelta(days=dias)
    pedido = Pedido(
        codigo=codigo or Pedido.generar_codigo(), sede_id=sede_id, invitado_nombre="Inv",
        invitado_telefono="987654321", invitado_email="i@prueba.com", modalidad="RECOJO",
        estado=estado, estado_pago=pago, subtotal=Decimal(total), descuento=0, costo_delivery=0,
        total=Decimal(total), estado_cambiado_at=fecha, created_at=fecha,
    )
    session.add(pedido)
    session.flush()
    session.add(DetallePedido(pedido_id=pedido.id, producto_id=producto_id, nombre_producto="x",
                              cantidad=cantidad, precio_unitario=Decimal(total) / cantidad))
    if pago == "CONFIRMADO":
        session.add(Pago(pedido_id=pedido.id, metodo="TARJETA", monto=Decimal(total), estado="CONFIRMADO", confirmado_at=fecha))
    elif pago == "REEMBOLSADO":
        session.add(Pago(pedido_id=pedido.id, metodo="TARJETA", monto=Decimal(total), estado="REEMBOLSADO", confirmado_at=fecha, reembolsado_at=fecha))
    elif pago == "FALLIDO":
        session.add(Pago(pedido_id=pedido.id, metodo="TARJETA", monto=Decimal(total), estado="FALLIDO"))
    session.commit()
    return pedido


@pytest.fixture
def escenario(session, sede_demo, sede_otra, platillo_visible, mesa_familiar):
    hoy = ahora_columna().date()
    for estado in ("pendiente", "confirmada", "cancelada"):
        session.add(Reserva(
            cliente_nombre="C", cliente_contacto="987654321", fecha=hoy, hora=ahora_columna().time(), num_personas=2,
            tipo_ocasion="familiar", estado=estado, codigo_confirmacion=f"POLL-{estado[:5].upper()}1",
            mesa_id=mesa_familiar.id, sede_id=sede_demo.id,
        ))
    session.add(Reserva(  # reserva de hoy en OTRA sede: no debe contarse en la sede 1
        cliente_nombre="C", cliente_contacto="987654321", fecha=hoy, hora=ahora_columna().time(), num_personas=2,
        tipo_ocasion="familiar", estado="confirmada", codigo_confirmacion="POLL-OTRA1",
        mesa_id=mesa_familiar.id, sede_id=sede_otra.id,
    ))
    session.commit()
    _pedido(session, sede_demo.id, platillo_visible.id, estado="LISTO", total="40.00", cantidad=2)
    _pedido(session, sede_demo.id, platillo_visible.id, estado="ENTREGADO", total="25.50", cantidad=1)
    _pedido(session, sede_demo.id, platillo_visible.id, estado="RECIBIDO", total="10.00", cantidad=1, pago="PENDIENTE")  # sin pago: no suma
    _pedido(session, sede_demo.id, platillo_visible.id, estado="CANCELADO", total="99.00", cantidad=9)   # no cuenta
    _pedido(session, sede_demo.id, platillo_visible.id, estado="ENTREGADO", total="77.00", cantidad=4, dias=1)  # ayer
    _pedido(session, sede_otra.id, platillo_visible.id, estado="EN_PREPARACION", total="30.00", cantidad=3)
    return sede_demo.id, sede_otra.id


def test_valores_esperados_por_sede_y_global(app, escenario):
    sede_1, sede_2 = escenario
    servicio = crear_servicio_reportes()
    uno = servicio.dashboard_del_dia(sede_1)
    assert uno["reservas_hoy"] == 2          # pendiente + confirmada; la cancelada no cuenta
    assert uno["pedidos_hoy"] == 2           # LISTO y ENTREGADO pagados (D1)
    assert uno["ingresos_estimados"] == 65.5 # 40 + 25.5; el RECIBIDO sin pago y el CANCELADO no suman
    assert uno["platillos_top"] == [{"nombre": "x", "total_pedido": 3}]
    dos = servicio.dashboard_del_dia(sede_2)
    assert dos["pedidos_hoy"] == 1 and dos["ingresos_estimados"] == 30.0 and dos["platillos_top"][0]["total_pedido"] == 3
    assert dos["reservas_hoy"] == 1          # solo la reserva de su sede
    todo = servicio.dashboard_del_dia(None)
    assert todo["pedidos_hoy"] == 3 and todo["ingresos_estimados"] == 95.5 and todo["reservas_hoy"] == 3


@pytest.mark.parametrize("sede", [1, 2, None])
def test_la_fachada_heredada_entrega_lo_mismo_que_reportes(app, escenario, sede):
    sede_id = {1: escenario[0], 2: escenario[1], None: None}[sede]
    assert crear_servicio_reportes().dashboard_del_dia(sede_id) == dashboard_heredado(sede_id)


def test_pedido_en_mesa_con_cuenta_abierta_no_suma_ingresos(app, session, escenario, platillo_visible):
    sede_1, _ = escenario
    antes = crear_servicio_reportes().dashboard_del_dia(sede_1)["ingresos_estimados"]
    _pedido(session, sede_1, platillo_visible.id, estado="EN_PREPARACION", total="50.00", pago="PENDIENTE")
    despues = crear_servicio_reportes().dashboard_del_dia(sede_1)
    assert despues["ingresos_estimados"] == antes      # sin pago confirmado no suma
    _pedido(session, sede_1, platillo_visible.id, estado="ENTREGADO", total="50.00", pago="CONFIRMADO")
    assert crear_servicio_reportes().dashboard_del_dia(sede_1)["ingresos_estimados"] == antes + 50.0


def test_pedido_reembolsado_o_fallido_no_suma_ingresos(app, session, escenario, platillo_visible):
    sede_1, _ = escenario
    antes = crear_servicio_reportes().dashboard_del_dia(sede_1)["ingresos_estimados"]
    _pedido(session, sede_1, platillo_visible.id, estado="ENTREGADO", total="20.00", pago="REEMBOLSADO")
    _pedido(session, sede_1, platillo_visible.id, estado="LISTO", total="20.00", pago="FALLIDO")
    assert crear_servicio_reportes().dashboard_del_dia(sede_1)["ingresos_estimados"] == antes


def test_sin_datos_devuelve_ceros(app):
    assert crear_servicio_reportes().dashboard_del_dia() == {
        "reservas_hoy": 0, "pedidos_hoy": 0, "ingresos_estimados": 0.0, "platillos_top": [],
    }


def test_el_top_se_limita_a_cinco_y_se_ordena_de_mayor_a_menor(app, session, sede_demo, categoria_pollos):
    from app.models.producto import Producto

    ids = []
    for i in range(7):
        producto = Producto(sede_id=sede_demo.id, nombre=f"Plato {i}", precio=10, activo=True, categoria_id=categoria_pollos.id)
        session.add(producto)
        session.flush()
        ids.append(producto.id)
    session.commit()
    for i, producto_id in enumerate(ids):
        _pedido(session, sede_demo.id, producto_id, total="10.00", cantidad=i + 1)
    top = crear_servicio_reportes().dashboard_del_dia(sede_demo.id)["platillos_top"]
    assert [p["total_pedido"] for p in top] == [7, 6, 5, 4, 3]
