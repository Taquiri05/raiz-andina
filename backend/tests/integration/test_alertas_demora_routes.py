"""GET /api/admin/alertas-demora: alertas del día, aisladas por sede."""
from datetime import datetime, timedelta

from app.jobs.pedido_jobs import alertar_pedidos_demorados
from app.models.pedido import Pedido
from app.models.pedido_alerta_demora import PedidoAlertaDemora
from app.core.domain.tiempo import ahora_columna

URL = "/api/admin/alertas-demora"


def _pedido(session, sede_id):
    pedido = Pedido(
        codigo=Pedido.generar_codigo(), sede_id=sede_id, invitado_nombre="Invitado",
        invitado_telefono="987000000", invitado_email="i@prueba.com", modalidad="RECOJO",
        estado="RECIBIDO", estado_pago="CONFIRMADO", subtotal=20, descuento=0,
        costo_delivery=0, total=20, estado_cambiado_at=ahora_columna() - timedelta(minutes=30),
    )
    session.add(pedido)
    session.commit()
    return pedido


def _dos_sedes(session, sede_demo, sede_otra):
    propio, ajeno = _pedido(session, sede_demo.id), _pedido(session, sede_otra.id)
    assert alertar_pedidos_demorados() == 2
    return propio, ajeno


def test_sin_token_responde_401(client):
    assert client.get(URL).status_code == 401


def test_roles_sin_permiso_reciben_403(client, token_cliente, token_cocina):
    assert client.get(URL, headers=token_cliente).status_code == 403
    assert client.get(URL, headers=token_cocina).status_code == 403


def test_admin_de_sede_solo_ve_las_alertas_de_su_sede(
    client, session, sede_demo, sede_otra, token_recepcionista, token_admin_sede2
):
    propio, ajeno = _dos_sedes(session, sede_demo, sede_otra)

    cuerpo = client.get(URL, headers=token_recepcionista).get_json()
    assert [a["pedido_id"] for a in cuerpo["alertas"]] == [propio.id] and cuerpo["total"] == 1
    assert set(cuerpo["alertas"][0]) == {
        "id", "pedido_id", "codigo", "sede_id", "estado", "umbral_min", "alertado_at"
    }
    otro = client.get(URL, headers=token_admin_sede2).get_json()
    assert [a["pedido_id"] for a in otro["alertas"]] == [ajeno.id]


def test_admin_de_sede_no_puede_ampliar_su_alcance_con_sede_id(
    client, session, sede_demo, sede_otra, token_recepcionista
):
    propio, _ = _dos_sedes(session, sede_demo, sede_otra)
    cuerpo = client.get(f"{URL}?sede_id={sede_otra.id}", headers=token_recepcionista).get_json()
    assert [a["pedido_id"] for a in cuerpo["alertas"]] == [propio.id]


def test_super_admin_ve_todas_y_puede_filtrar_por_sede(
    client, session, sede_demo, sede_otra, token_admin
):
    _, ajeno = _dos_sedes(session, sede_demo, sede_otra)
    assert client.get(URL, headers=token_admin).get_json()["total"] == 2
    filtrado = client.get(f"{URL}?sede_id={sede_otra.id}", headers=token_admin).get_json()
    assert [a["pedido_id"] for a in filtrado["alertas"]] == [ajeno.id]


def test_solo_devuelve_las_alertas_de_hoy_y_vacio_es_lista_vacia(
    client, session, sede_demo, token_recepcionista
):
    assert client.get(URL, headers=token_recepcionista).get_json() == {"alertas": [], "total": 0}
    pedido = _pedido(session, sede_demo.id)
    session.add(PedidoAlertaDemora(
        pedido_id=pedido.id, sede_id=sede_demo.id, estado="RECIBIDO", umbral_min=15,
        alertado_at=ahora_columna() - timedelta(days=1, minutes=5),
    ))
    session.commit()
    assert client.get(URL, headers=token_recepcionista).get_json()["total"] == 0


def test_paginacion_reparte_las_alertas_y_conserva_el_alcance_por_sede(
    client, session, sede_demo, sede_otra, token_recepcionista
):
    for _ in range(3):
        _pedido(session, sede_demo.id)
    _pedido(session, sede_otra.id)
    assert alertar_pedidos_demorados() == 4

    primera = client.get(f"{URL}?page=1&page_size=2", headers=token_recepcionista).get_json()
    segunda = client.get(f"{URL}?page=2&page_size=2", headers=token_recepcionista).get_json()
    assert (primera["total"], primera["page"], primera["page_size"], primera["pages"]) == (3, 1, 2, 2)
    assert len(primera["items"]) == 2 and len(segunda["items"]) == 1
    ids = [a["id"] for a in primera["items"] + segunda["items"]]
    assert len(set(ids)) == 3
    assert {a["sede_id"] for a in primera["items"] + segunda["items"]} == {sede_demo.id}
    assert "alertas" not in primera


def test_paginacion_usa_veinte_por_defecto_y_acota_a_cien(client, session, sede_demo, token_recepcionista):
    _pedido(session, sede_demo.id)
    assert alertar_pedidos_demorados() == 1
    defecto = client.get(f"{URL}?page=1", headers=token_recepcionista).get_json()
    assert defecto["page_size"] == 20
    grande = client.get(f"{URL}?page_size=9999", headers=token_recepcionista).get_json()
    assert grande["page_size"] == 100 and grande["page"] == 1
    vacia = client.get(f"{URL}?page=5&page_size=2", headers=token_recepcionista).get_json()
    assert vacia["items"] == [] and vacia["total"] == 1
