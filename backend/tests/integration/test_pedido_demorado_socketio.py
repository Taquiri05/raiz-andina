"""La alerta de pedido demorado llega solo al administrador de su sede (HU-25, HU-35)."""
from datetime import datetime, timedelta

from app.extensions import socketio
from app.jobs.pedido_jobs import alertar_pedidos_demorados
from app.models.pedido import Pedido
from app.core.domain.tiempo import ahora_columna


def _pedido_demorado(session, sede_id):
    pedido = Pedido(
        codigo=Pedido.generar_codigo(), sede_id=sede_id, invitado_nombre="Invitado",
        invitado_telefono="987000000", invitado_email="i@prueba.com", modalidad="RECOJO",
        estado="EN_PREPARACION", estado_pago="CONFIRMADO", subtotal=20, descuento=0,
        costo_delivery=0, total=20, estado_cambiado_at=ahora_columna() - timedelta(minutes=40),
    )
    session.add(pedido)
    session.commit()
    return pedido


def _conectar(app, cabecera, sede_id):
    cliente = socketio.test_client(app, auth={"token": cabecera["Authorization"].split(" ", 1)[1]})
    respuesta = cliente.emit("unirse_alertas_operativas", {"sede_id": sede_id}, callback=True)
    cliente.get_received()
    return cliente, respuesta


def _demoras(cliente):
    return [e for e in cliente.get_received() if e["name"] == "pedido_demorado"]


def test_alerta_llega_solo_al_admin_de_la_sede_del_pedido(
    app, session, sede_demo, sede_otra, token_recepcionista, token_admin_sede2
):
    propio, ok_propio = _conectar(app, token_recepcionista, sede_demo.id)
    ajeno, ok_ajeno = _conectar(app, token_admin_sede2, sede_otra.id)
    assert ok_propio == {"ok": True} and ok_ajeno == {"ok": True}
    pedido = _pedido_demorado(session, sede_demo.id)

    assert alertar_pedidos_demorados() == 1

    recibidas = _demoras(propio)
    assert len(recibidas) == 1
    datos = recibidas[0]["args"][0]
    assert datos["pedido_id"] == pedido.id and datos["codigo"] == pedido.codigo
    assert datos["estado"] == "EN_PREPARACION" and datos["umbral_min"] == 15
    assert datos["demora_min"] >= 40
    assert _demoras(ajeno) == []


def test_no_repite_la_alerta_al_correr_otra_vez_la_tarea(app, session, sede_demo, token_recepcionista):
    cliente, _ = _conectar(app, token_recepcionista, sede_demo.id)
    _pedido_demorado(session, sede_demo.id)
    alertar_pedidos_demorados()
    alertar_pedidos_demorados()
    assert len(_demoras(cliente)) == 1


def test_cocina_y_admin_ajeno_no_pueden_unirse_a_la_sala(
    app, sede_demo, sede_otra, token_cocina, token_recepcionista
):
    _, cocina = _conectar(app, token_cocina, sede_demo.id)
    _, ajena = _conectar(app, token_recepcionista, sede_otra.id)
    assert cocina == {"ok": False} and ajena == {"ok": False}
