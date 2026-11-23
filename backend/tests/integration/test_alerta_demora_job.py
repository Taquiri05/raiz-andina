"""Job de alerta de pedido demorado contra la persistencia real (RF-PED-11, HU-25)."""
from datetime import datetime, timedelta

from app.core.events import subscribe
from app.jobs.pedido_jobs import alertar_pedidos_demorados
from app.models.parametro import Parametro
from app.models.pedido import Pedido
from app.models.pedido_alerta_demora import PedidoAlertaDemora
from app.core.domain.tiempo import ahora_columna


def _pedido(session, sede_id, *, estado="RECIBIDO", estado_pago="CONFIRMADO", hace_min=30, pagado_hace_min=None):
    ahora = ahora_columna()
    pedido = Pedido(
        codigo=Pedido.generar_codigo(), sede_id=sede_id, invitado_nombre="Invitado",
        invitado_telefono="987000000", invitado_email="i@prueba.com", modalidad="RECOJO",
        estado=estado, estado_pago=estado_pago, subtotal=20, descuento=0, costo_delivery=0,
        total=20, estado_cambiado_at=ahora - timedelta(minutes=hace_min),
        pagado_at=None if pagado_hace_min is None else ahora - timedelta(minutes=pagado_hace_min),
    )
    session.add(pedido)
    session.commit()
    return pedido


def _capturar():
    recibidos = []
    retirar = subscribe("pedido_demorado", recibidos.append)
    return recibidos, retirar


def test_alerta_pedido_pagado_demorado_y_publica_despues_del_commit(app, session, sede_demo):
    pedido = _pedido(session, sede_demo.id, hace_min=20)
    recibidos, retirar = _capturar()
    try:
        assert alertar_pedidos_demorados() == 1
    finally:
        retirar()
    assert len(recibidos) == 1 and recibidos[0]["pedido_id"] == pedido.id
    assert recibidos[0]["sede_id"] == sede_demo.id and recibidos[0]["umbral_min"] == 15
    # Al publicarse, la alerta ya estaba confirmada en la base.
    assert PedidoAlertaDemora.query.filter_by(pedido_id=pedido.id, estado="RECIBIDO").count() == 1


def test_idempotente_una_alerta_por_pedido_y_estado(app, session, sede_demo):
    pedido = _pedido(session, sede_demo.id)
    assert alertar_pedidos_demorados() == 1
    assert alertar_pedidos_demorados() == 0
    pedido.estado = "EN_PREPARACION"
    pedido.estado_cambiado_at = ahora_columna() - timedelta(minutes=20)
    session.commit()
    assert alertar_pedidos_demorados() == 1
    assert PedidoAlertaDemora.query.filter_by(pedido_id=pedido.id).count() == 2


def test_excluye_estados_finales_pago_pendiente_y_pedidos_recientes(app, session, sede_demo):
    _pedido(session, sede_demo.id, estado="ENTREGADO")
    _pedido(session, sede_demo.id, estado="CANCELADO")
    _pedido(session, sede_demo.id, estado_pago="PENDIENTE")
    _pedido(session, sede_demo.id, hace_min=5)
    assert alertar_pedidos_demorados() == 0
    assert PedidoAlertaDemora.query.count() == 0


def test_pedido_pagado_tarde_cuenta_desde_el_pago(app, session, sede_demo):
    _pedido(session, sede_demo.id, hace_min=40, pagado_hace_min=3)
    assert alertar_pedidos_demorados() == 0


def test_umbral_por_sede_y_global_salen_de_parametros(app, session, sede_demo, sede_otra):
    session.add(Parametro(sede_id=None, clave="pedido_alerta_min", valor="25"))
    session.add(Parametro(sede_id=sede_demo.id, clave="pedido_alerta_min", valor="5"))
    session.commit()
    a = _pedido(session, sede_demo.id, hace_min=10)   # umbral propio 5 -> alerta
    _pedido(session, sede_otra.id, hace_min=10)       # global 25 -> no alerta
    recibidos, retirar = _capturar()
    try:
        assert alertar_pedidos_demorados() == 1
    finally:
        retirar()
    assert recibidos[0]["pedido_id"] == a.id and recibidos[0]["umbral_min"] == 5


def test_sin_parametro_usa_15_y_valor_invalido_cae_al_defecto(app, session, sede_demo):
    session.add(Parametro(sede_id=None, clave="pedido_alerta_min", valor="no-numero"))
    session.commit()
    _pedido(session, sede_demo.id, hace_min=16)
    assert alertar_pedidos_demorados() == 1


def test_un_suscriptor_defectuoso_no_revierte_la_alerta(app, session, sede_demo):
    pedido = _pedido(session, sede_demo.id)

    def roto(datos):
        raise RuntimeError("falla del consumidor")

    retirar = subscribe("pedido_demorado", roto)
    try:
        assert alertar_pedidos_demorados() == 1
    finally:
        retirar()
    assert PedidoAlertaDemora.query.filter_by(pedido_id=pedido.id).count() == 1


def test_la_restriccion_unica_evita_duplicados_en_carrera(app, session, sede_demo):
    from app.modules.pedidos.domain import PedidoEnCurso
    from app.modules.pedidos.infrastructure.alerta_demora import SqlAlchemyRepositorioAlertasDemora

    pedido = _pedido(session, sede_demo.id)
    ahora = ahora_columna()
    vista = PedidoEnCurso(pedido.id, pedido.codigo, pedido.sede_id, "RECIBIDO", ahora, None)
    repo = SqlAlchemyRepositorioAlertasDemora(session)
    assert repo.registrar_si_nueva(vista, 15, ahora) is True
    assert repo.registrar_si_nueva(vista, 15, ahora) is False
    session.commit()
    assert PedidoAlertaDemora.query.count() == 1
