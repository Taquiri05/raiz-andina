"""Cupón de Fidelización aplicado al crear un pedido (HU-42 CA2/CA3) y devuelto al cancelarse."""
from datetime import timedelta
from decimal import Decimal

import pytest

from app.core.domain.tiempo import ahora_columna
from app.jobs.pedido_jobs import cancelar_pedidos_pago_vencido
from app.models.fidelizacion import CatalogoCupon, CuentaFidelizacion, Cupon
from app.models.pedido import Pedido
from app.models.usuario import Usuario


@pytest.fixture
def cupon(session, usuario_cliente):
    """Cupón de S/ 10 (mínimo S/ 30) del cliente de prueba."""
    item = CatalogoCupon(nombre="S/ 10", puntos_requeridos=100, tipo_descuento="MONTO", valor=Decimal("10"),
                         monto_minimo_pedido=Decimal("30"), vigencia_dias=30, nivel_minimo="BRONCE", activo=True)
    session.add(item)
    session.flush()
    nuevo = Cupon(codigo="CPTEST0001", catalogo_id=item.id, usuario_id=usuario_cliente.id, estado="DISPONIBLE",
                  vence_at=ahora_columna() + timedelta(days=10))
    session.add(nuevo)
    session.commit()
    return nuevo.id


def _cuerpo(sede_id, producto_id, cantidad=1, **extra):
    return {"sede_id": sede_id, "modalidad": "RECOJO", "items": [{"producto_id": producto_id, "cantidad": cantidad}], **extra}


def _crear(client, token, sede, producto, **extra):
    return client.post("/api/pedidos", headers=token, json=_cuerpo(sede.id, producto.id, **extra))


def test_el_descuento_se_refleja_en_el_total_y_el_cupon_queda_usado(
    client, session, sede_demo, platillo_visible, token_cliente, cupon
):
    respuesta = _crear(client, token_cliente, sede_demo, platillo_visible, cupon_codigo="CPTEST0001")
    assert respuesta.status_code == 201
    cuerpo = respuesta.get_json()
    assert cuerpo["subtotal"] == 38.5 and cuerpo["descuento"] == 10.0 and cuerpo["total"] == 28.5
    session.expire_all()
    assert session.get(Cupon, cupon).estado == "USADO"
    assert session.get(Pedido, cuerpo["id"]).cupon_id == cupon


def test_un_pedido_sin_cupon_conserva_exactamente_su_contrato(client, sede_demo, platillo_visible, token_cliente):
    cuerpo = _crear(client, token_cliente, sede_demo, platillo_visible).get_json()
    assert cuerpo["descuento"] == 0.0 and cuerpo["total"] == 38.5
    assert "cupon_id" not in cuerpo and "cupon_codigo" not in cuerpo


def test_el_seguimiento_expone_subtotal_descuento_y_codigo_del_cupon(
    client, sede_demo, platillo_visible, token_cliente, cupon
):
    codigo = _crear(client, token_cliente, sede_demo, platillo_visible, cupon_codigo="CPTEST0001").get_json()["codigo"]
    cuerpo = client.get(f"/api/pedidos/estado/{codigo}", headers=token_cliente).get_json()
    assert cuerpo["subtotal"] == 38.5 and cuerpo["descuento"] == 10.0 and cuerpo["total"] == 28.5
    assert cuerpo["cupon_codigo"] == "CPTEST0001"


def test_el_seguimiento_de_un_pedido_sin_cupon_no_trae_codigo_de_cupon(
    client, sede_demo, platillo_visible, token_cliente
):
    codigo = _crear(client, token_cliente, sede_demo, platillo_visible).get_json()["codigo"]
    cuerpo = client.get(f"/api/pedidos/estado/{codigo}", headers=token_cliente).get_json()
    assert cuerpo["descuento"] == 0.0 and cuerpo["cupon_codigo"] is None


def test_un_cupon_viejo_con_caracteres_ambiguos_se_sigue_aplicando(
    client, session, sede_demo, platillo_visible, token_cliente, usuario_cliente
):
    item = CatalogoCupon(nombre="Viejo", puntos_requeridos=100, tipo_descuento="MONTO", valor=Decimal("10"),
                         monto_minimo_pedido=Decimal("0"), vigencia_dias=30, nivel_minimo="BRONCE", activo=True)
    session.add(item)
    session.flush()
    session.add(Cupon(codigo="CP0O1ILL0I", catalogo_id=item.id, usuario_id=usuario_cliente.id, estado="DISPONIBLE",
                      vence_at=ahora_columna() + timedelta(days=10)))
    session.commit()
    respuesta = _crear(client, token_cliente, sede_demo, platillo_visible, cupon_codigo="CP0O1ILL0I")
    assert respuesta.status_code == 201 and respuesta.get_json()["descuento"] == 10.0


def test_el_cupon_se_usa_una_sola_vez(client, session, sede_demo, platillo_visible, token_cliente, cupon):
    assert _crear(client, token_cliente, sede_demo, platillo_visible, cupon_codigo="CPTEST0001").status_code == 201
    segundo = _crear(client, token_cliente, sede_demo, platillo_visible, cupon_codigo="CPTEST0001")
    assert segundo.status_code == 409 and segundo.get_json()["campo"] == "cupon_codigo"
    assert Pedido.query.count() == 1


def test_el_codigo_no_distingue_mayusculas(client, sede_demo, platillo_visible, token_cliente, cupon):
    assert _crear(client, token_cliente, sede_demo, platillo_visible, cupon_codigo=" cptest0001 ").status_code == 201


def test_un_invitado_no_puede_usar_cupones(client, sede_demo, platillo_visible, cupon):
    cuerpo = _cuerpo(sede_demo.id, platillo_visible.id, cupon_codigo="CPTEST0001")
    cuerpo.update(invitado_nombre="Invitado", invitado_telefono="987654321", invitado_email="i@prueba.com")
    respuesta = client.post("/api/pedidos", json=cuerpo)
    assert respuesta.status_code == 403 and respuesta.get_json()["campo"] == "cupon_codigo"
    assert Pedido.query.count() == 0


def test_cupon_ajeno_vencido_o_bajo_el_minimo_no_crea_pedido_ni_consume_el_cupon(
    client, session, sede_demo, platillo_visible, token_cliente, token_cliente2, cupon
):
    assert _crear(client, token_cliente2, sede_demo, platillo_visible, cupon_codigo="CPTEST0001").status_code == 404
    assert _crear(client, token_cliente, sede_demo, platillo_visible, cupon_codigo="NOEXISTE00").status_code == 404

    session.get(Cupon, cupon).vence_at = ahora_columna() - timedelta(minutes=1)
    session.commit()
    assert _crear(client, token_cliente, sede_demo, platillo_visible, cupon_codigo="CPTEST0001").status_code == 409

    session.get(Cupon, cupon).vence_at = ahora_columna() + timedelta(days=1)
    session.get(CatalogoCupon, session.get(Cupon, cupon).catalogo_id).monto_minimo_pedido = Decimal("100")
    session.commit()
    assert _crear(client, token_cliente, sede_demo, platillo_visible, cupon_codigo="CPTEST0001").status_code == 422

    session.expire_all()
    assert session.get(Cupon, cupon).estado == "DISPONIBLE" and Pedido.query.count() == 0


def test_un_pedido_con_productos_invalidos_no_consume_el_cupon(client, session, sede_demo, token_cliente, cupon):
    respuesta = client.post("/api/pedidos", headers=token_cliente,
                            json=_cuerpo(sede_demo.id, 9999, cupon_codigo="CPTEST0001"))
    assert respuesta.status_code == 422
    session.expire_all()
    assert session.get(Cupon, cupon).estado == "DISPONIBLE"


def test_el_descuento_no_baja_de_cero_con_un_cupon_mayor_al_subtotal(
    client, session, sede_demo, platillo_visible, token_cliente, cupon
):
    session.get(CatalogoCupon, session.get(Cupon, cupon).catalogo_id).valor = Decimal("500")
    session.commit()
    cuerpo = _crear(client, token_cliente, sede_demo, platillo_visible, cupon_codigo="CPTEST0001").get_json()
    assert cuerpo["descuento"] == 38.5 and cuerpo["total"] == 0.0


def test_cancelar_por_falta_de_pago_devuelve_el_cupon_y_se_puede_reutilizar(
    client, session, sede_demo, platillo_visible, token_cliente, cupon
):
    pedido = _crear(client, token_cliente, sede_demo, platillo_visible, cupon_codigo="CPTEST0001").get_json()
    session.get(Pedido, pedido["id"]).created_at = ahora_columna() - timedelta(minutes=120)
    session.commit()
    assert cancelar_pedidos_pago_vencido() == 1
    session.expire_all()
    assert session.get(Cupon, cupon).estado == "DISPONIBLE"
    assert session.get(Pedido, pedido["id"]).cupon_id is None
    nuevo = _crear(client, token_cliente, sede_demo, platillo_visible, cupon_codigo="CPTEST0001")
    assert nuevo.status_code == 201 and nuevo.get_json()["total"] == 28.5


def test_cancelar_a_mano_devuelve_el_cupon_vigente_y_deja_vencido_al_expirado(
    client, session, sede_demo, platillo_visible, token_cliente, token_recepcionista, cupon
):
    pedido = _crear(client, token_cliente, sede_demo, platillo_visible, cupon_codigo="CPTEST0001").get_json()
    session.get(Cupon, cupon).vence_at = ahora_columna() - timedelta(hours=1)  # venció mientras tanto
    session.commit()
    respuesta = client.patch(f"/api/pedidos/{pedido['id']}/estado", headers=token_recepcionista,
                             json={"estado": "CANCELADO"})
    assert respuesta.status_code == 200
    session.expire_all()
    assert session.get(Cupon, cupon).estado == "VENCIDO"

    otro = _crear(client, token_cliente, sede_demo, platillo_visible)
    assert otro.status_code == 201


def test_cancelar_a_mano_con_cupon_vigente_lo_deja_disponible(
    client, session, sede_demo, platillo_visible, token_cliente, token_recepcionista, cupon
):
    pedido = _crear(client, token_cliente, sede_demo, platillo_visible, cupon_codigo="CPTEST0001").get_json()
    client.patch(f"/api/pedidos/{pedido['id']}/estado", headers=token_recepcionista, json={"estado": "CANCELADO"})
    session.expire_all()
    assert session.get(Cupon, cupon).estado == "DISPONIBLE"


def test_entregar_acredita_puntos_sobre_el_total_ya_descontado(
    client, session, sede_demo, platillo_visible, token_cliente, token_cocina, token_recepcionista, cupon
):
    pedido = _crear(client, token_cliente, sede_demo, platillo_visible, cupon_codigo="CPTEST0001").get_json()
    client.post(f"/api/dev/pedidos/{pedido['id']}/confirmar-pago")
    url = f"/api/pedidos/{pedido['id']}/estado"
    client.patch(url, headers=token_cocina, json={"estado": "EN_PREPARACION"})
    client.patch(url, headers=token_cocina, json={"estado": "LISTO"})
    client.patch(url, headers=token_recepcionista, json={"estado": "ENTREGADO"})
    usuario = Usuario.query.filter_by(email="cliente@prueba.com").one()
    session.expire_all()
    assert session.get(CuentaFidelizacion, usuario.id).saldo_puntos == 28  # 28.50 pagado -> 28
    # Entregado no devuelve el cupón.
    assert session.get(Cupon, cupon).estado == "USADO"
