"""Atención en mesa por HTTP: cuentas, pedidos en mesa, cocina, cobro y aislamiento por sede."""
from decimal import Decimal

import pytest

from app.models.cuenta import Cuenta
from app.models.insumo import Insumo
from app.models.mesa import Mesa
from app.models.movimiento_inventario import MovimientoInventario
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.models.receta import Receta


@pytest.fixture
def mesa(session, mesa_familiar):
    return session.get(Mesa, mesa_familiar.id)


def _abrir(client, token, mesa_id, **extra):
    return client.post("/api/cuentas", headers=token, json={"mesa_id": mesa_id, **extra})


def _pedido(client, token, cuenta_id, producto_id, cantidad=1):
    return client.post(
        f"/api/cuentas/{cuenta_id}/pedidos", headers=token,
        json={"items": [{"producto_id": producto_id, "cantidad": cantidad}]},
    )


def _con_receta(session, producto_id, sede_id, stock="10", por_plato="2"):
    insumo = Insumo(sede_id=sede_id, nombre="Pollo", unidad="KG", stock_actual=Decimal(stock),
                    stock_minimo=Decimal("1"))
    session.add(insumo)
    session.flush()
    session.add(Receta(producto_id=producto_id, insumo_id=insumo.id, cantidad=Decimal(por_plato)))
    session.commit()
    return insumo.id


class TestAbrirCuenta:
    def test_abre_cuenta_y_ocupa_la_mesa(self, client, session, mesa, token_mozo):
        respuesta = _abrir(client, token_mozo, mesa.id)
        assert respuesta.status_code == 201
        cuerpo = respuesta.get_json()
        assert cuerpo["estado"] == "ABIERTA" and cuerpo["total"] == 0 and cuerpo["mesa_numero"] == mesa.numero
        session.expire_all()
        assert session.get(Mesa, mesa.id).estado == "OCUPADA"

    def test_segundo_mozo_recibe_409_con_la_cuenta_existente(self, client, mesa, token_mozo, token_mozo2):
        primera = _abrir(client, token_mozo, mesa.id).get_json()
        segunda = _abrir(client, token_mozo2, mesa.id)
        assert segunda.status_code == 409
        cuerpo = segunda.get_json()
        assert cuerpo["codigo"] == "mesa_con_cuenta_abierta" and cuerpo["cuenta"]["id"] == primera["id"]

    def test_el_indice_unico_es_la_ultima_defensa_si_se_pierde_la_carrera(
        self, client, session, mesa, token_mozo, token_mozo2, monkeypatch
    ):
        """Simula que el segundo mozo no ve la cuenta del primero: el índice la rechaza."""
        from app.modules.atencion_mesa.infrastructure.repositories import CuentasSqlAlchemy

        primera = _abrir(client, token_mozo, mesa.id).get_json()
        original = CuentasSqlAlchemy.abierta_de_mesa
        llamadas = {"n": 0}

        def ciego_la_primera_vez(self, mesa_id):
            llamadas["n"] += 1
            return None if llamadas["n"] == 1 else original(self, mesa_id)

        monkeypatch.setattr(CuentasSqlAlchemy, "abierta_de_mesa", ciego_la_primera_vez)
        segunda = _abrir(client, token_mozo2, mesa.id)
        assert segunda.status_code == 409 and segunda.get_json()["cuenta"]["id"] == primera["id"]
        assert Cuenta.query.filter_by(mesa_id=mesa.id, estado="ABIERTA").count() == 1

    def test_mesa_de_otra_sede_se_responde_como_inexistente(self, client, mesa, token_mozo_sede2):
        assert _abrir(client, token_mozo_sede2, mesa.id).status_code == 404

    def test_solo_el_mozo_abre_cuentas(self, client, mesa, token_recepcionista, token_cocina, token_cliente):
        for cabecera in (token_recepcionista, token_cocina, token_cliente):
            assert _abrir(client, cabecera, mesa.id).status_code == 403
        assert client.post("/api/cuentas", json={"mesa_id": mesa.id}).status_code == 401

    def test_mesa_inexistente_y_cuerpo_invalido(self, client, token_mozo):
        assert _abrir(client, token_mozo, 9999).status_code == 404
        assert client.post("/api/cuentas", headers=token_mozo, json={}).status_code == 400


class TestPedidosEnMesa:
    def test_toma_varios_pedidos_y_suma_el_total(self, client, session, mesa, platillo_visible, token_mozo):
        cuenta = _abrir(client, token_mozo, mesa.id).get_json()
        primero = _pedido(client, token_mozo, cuenta["id"], platillo_visible.id, 2)
        segundo = _pedido(client, token_mozo, cuenta["id"], platillo_visible.id, 1)
        assert primero.status_code == 201 and segundo.status_code == 201
        assert primero.get_json()["total"] == 77.0
        detalle = client.get(f"/api/cuentas/{cuenta['id']}", headers=token_mozo).get_json()
        assert detalle["total"] == 115.5 and len(detalle["pedidos"]) == 2
        pedido = session.get(Pedido, primero.get_json()["id"])
        assert pedido.modalidad == "EN_MESA" and pedido.estado == "RECIBIDO" and pedido.estado_pago == "PENDIENTE"
        assert pedido.enviado_cocina_at is None and pedido.usuario_id is None and pedido.invitado_nombre is None

    def test_el_precio_no_se_acepta_del_cliente(self, client, mesa, platillo_visible, token_mozo):
        cuenta = _abrir(client, token_mozo, mesa.id).get_json()
        respuesta = client.post(
            f"/api/cuentas/{cuenta['id']}/pedidos", headers=token_mozo,
            json={"items": [{"producto_id": platillo_visible.id, "cantidad": 1, "precio_unitario": 1}]},
        )
        assert respuesta.status_code == 400

    def test_producto_inexistente_da_422(self, client, mesa, token_mozo):
        cuenta = _abrir(client, token_mozo, mesa.id).get_json()
        respuesta = _pedido(client, token_mozo, cuenta["id"], 999)
        assert respuesta.status_code == 422 and respuesta.get_json()["detalles"][0]["producto_id"] == 999

    def test_solo_el_dueno_de_la_cuenta_la_opera(self, client, mesa, platillo_visible, token_mozo, token_mozo2):
        cuenta = _abrir(client, token_mozo, mesa.id).get_json()
        assert _pedido(client, token_mozo2, cuenta["id"], platillo_visible.id).status_code == 403
        assert client.post(f"/api/cuentas/{cuenta['id']}/cierre", headers=token_mozo2,
                           json={"metodo": "EFECTIVO"}).status_code == 403

    def test_cuenta_de_otra_sede_no_se_revela(self, client, mesa, platillo_visible, token_mozo, token_mozo_sede2):
        cuenta = _abrir(client, token_mozo, mesa.id).get_json()
        assert _pedido(client, token_mozo_sede2, cuenta["id"], platillo_visible.id).status_code == 404
        assert client.get(f"/api/cuentas/{cuenta['id']}", headers=token_mozo_sede2).status_code == 404


class TestEnviarACocina:
    def test_descuenta_stock_al_enviar_y_aparece_en_el_kds(
        self, client, session, mesa, platillo_visible, sede_demo, token_mozo, token_cocina
    ):
        insumo_id = _con_receta(session, platillo_visible.id, sede_demo.id, stock="10", por_plato="2")
        cuenta = _abrir(client, token_mozo, mesa.id).get_json()
        pedido = _pedido(client, token_mozo, cuenta["id"], platillo_visible.id, 2).get_json()

        antes = client.get("/api/cocina/pedidos", headers=token_cocina).get_json()
        assert pedido["id"] not in [p["id"] for p in antes]
        session.expire_all()
        assert session.get(Insumo, insumo_id).stock_actual == Decimal("10")

        enviado = client.post(f"/api/pedidos/{pedido['id']}/enviar-cocina", headers=token_mozo)
        assert enviado.status_code == 200
        session.expire_all()
        assert session.get(Insumo, insumo_id).stock_actual == Decimal("6")
        salida = MovimientoInventario.query.filter_by(pedido_id=pedido["id"], tipo="SALIDA_VENTA").one()
        assert salida.cantidad == Decimal("-4")

        kds = client.get("/api/cocina/pedidos", headers=token_cocina).get_json()
        fila = next(p for p in kds if p["id"] == pedido["id"])
        assert fila["modalidad"] == "EN_MESA" and fila["mesa_numero"] == mesa.numero
        assert fila["cliente_nombre_corto"] is None  # pedido en mesa: sin nombre de cliente
        assert "total" not in fila

    def test_no_se_envia_dos_veces_ni_se_descuenta_dos_veces(
        self, client, session, mesa, platillo_visible, sede_demo, token_mozo
    ):
        insumo_id = _con_receta(session, platillo_visible.id, sede_demo.id)
        cuenta = _abrir(client, token_mozo, mesa.id).get_json()
        pedido = _pedido(client, token_mozo, cuenta["id"], platillo_visible.id).get_json()
        assert client.post(f"/api/pedidos/{pedido['id']}/enviar-cocina", headers=token_mozo).status_code == 200
        assert client.post(f"/api/pedidos/{pedido['id']}/enviar-cocina", headers=token_mozo).status_code == 409
        session.expire_all()
        assert session.get(Insumo, insumo_id).stock_actual == Decimal("8")

    def test_sin_stock_no_envia_y_no_deja_cambios(
        self, client, session, mesa, platillo_visible, sede_demo, token_mozo
    ):
        insumo_id = _con_receta(session, platillo_visible.id, sede_demo.id, stock="1", por_plato="2")
        cuenta = _abrir(client, token_mozo, mesa.id).get_json()
        pedido = _pedido(client, token_mozo, cuenta["id"], platillo_visible.id).get_json()
        respuesta = client.post(f"/api/pedidos/{pedido['id']}/enviar-cocina", headers=token_mozo)
        assert respuesta.status_code == 409 and respuesta.get_json()["campo"] == "stock"
        session.expire_all()
        assert session.get(Pedido, pedido["id"]).enviado_cocina_at is None
        assert session.get(Insumo, insumo_id).stock_actual == Decimal("1")

    def test_cocina_mueve_el_flujo_sin_pago_y_el_mozo_no(
        self, client, mesa, platillo_visible, token_mozo, token_cocina
    ):
        cuenta = _abrir(client, token_mozo, mesa.id).get_json()
        pedido = _pedido(client, token_mozo, cuenta["id"], platillo_visible.id).get_json()
        url = f"/api/pedidos/{pedido['id']}/estado"
        # Sin enviar, ni siquiera cocina puede prepararlo.
        assert client.patch(url, headers=token_cocina, json={"estado": "EN_PREPARACION"}).status_code == 409
        client.post(f"/api/pedidos/{pedido['id']}/enviar-cocina", headers=token_mozo)
        # El Mozo no puede avanzar la cocina.
        for estado in ("EN_PREPARACION", "LISTO", "CANCELADO"):
            assert client.patch(url, headers=token_mozo, json={"estado": estado}).status_code == 403
        assert client.patch(url, headers=token_cocina, json={"estado": "EN_PREPARACION"}).status_code == 200
        assert client.patch(url, headers=token_cocina, json={"estado": "LISTO"}).status_code == 200
        # Cocina no entrega; el Mozo sí.
        assert client.patch(url, headers=token_cocina, json={"estado": "ENTREGADO"}).status_code == 403
        assert client.patch(url, headers=token_mozo, json={"estado": "ENTREGADO"}).status_code == 200

    def test_el_mozo_no_toca_pedidos_de_delivery(self, client, pedido_pedidos, token_mozo):
        url = f"/api/pedidos/{pedido_pedidos.id}/estado"
        assert client.patch(url, headers=token_mozo, json={"estado": "ENTREGADO"}).status_code == 403

    def test_un_mozo_de_otra_sede_no_entrega_pedidos_ajenos(
        self, client, mesa, platillo_visible, token_mozo, token_mozo_sede2, token_cocina
    ):
        cuenta = _abrir(client, token_mozo, mesa.id).get_json()
        pedido = _pedido(client, token_mozo, cuenta["id"], platillo_visible.id).get_json()
        client.post(f"/api/pedidos/{pedido['id']}/enviar-cocina", headers=token_mozo)
        url = f"/api/pedidos/{pedido['id']}/estado"
        client.patch(url, headers=token_cocina, json={"estado": "EN_PREPARACION"})
        client.patch(url, headers=token_cocina, json={"estado": "LISTO"})
        assert client.patch(url, headers=token_mozo_sede2, json={"estado": "ENTREGADO"}).status_code == 404


class TestCancelarPedido:
    def test_cancelar_antes_de_enviar_recalcula_la_cuenta(self, client, mesa, platillo_visible, token_mozo):
        cuenta = _abrir(client, token_mozo, mesa.id).get_json()
        a = _pedido(client, token_mozo, cuenta["id"], platillo_visible.id).get_json()
        _pedido(client, token_mozo, cuenta["id"], platillo_visible.id)
        respuesta = client.post(f"/api/pedidos/{a['id']}/cancelar", headers=token_mozo)
        assert respuesta.status_code == 200 and respuesta.get_json()["total_cuenta"] == 38.5

    def test_cancelar_tras_enviar_revierte_el_stock_y_sale_del_kds(
        self, client, session, mesa, platillo_visible, sede_demo, token_mozo, token_cocina
    ):
        insumo_id = _con_receta(session, platillo_visible.id, sede_demo.id)
        cuenta = _abrir(client, token_mozo, mesa.id).get_json()
        pedido = _pedido(client, token_mozo, cuenta["id"], platillo_visible.id).get_json()
        client.post(f"/api/pedidos/{pedido['id']}/enviar-cocina", headers=token_mozo)
        assert client.post(f"/api/pedidos/{pedido['id']}/cancelar", headers=token_mozo).status_code == 200
        session.expire_all()
        assert session.get(Insumo, insumo_id).stock_actual == Decimal("10")
        assert MovimientoInventario.query.filter_by(pedido_id=pedido["id"], tipo="REVERSION").count() == 1
        kds = client.get("/api/cocina/pedidos", headers=token_cocina).get_json()
        assert pedido["id"] not in [p["id"] for p in kds]

    def test_no_se_cancela_en_preparacion(self, client, mesa, platillo_visible, token_mozo, token_cocina):
        cuenta = _abrir(client, token_mozo, mesa.id).get_json()
        pedido = _pedido(client, token_mozo, cuenta["id"], platillo_visible.id).get_json()
        client.post(f"/api/pedidos/{pedido['id']}/enviar-cocina", headers=token_mozo)
        client.patch(f"/api/pedidos/{pedido['id']}/estado", headers=token_cocina, json={"estado": "EN_PREPARACION"})
        assert client.post(f"/api/pedidos/{pedido['id']}/cancelar", headers=token_mozo).status_code == 422


class TestCierreConCobro:
    def _entregado(self, client, token_mozo, token_cocina, cuenta_id, producto_id):
        pedido = _pedido(client, token_mozo, cuenta_id, producto_id).get_json()
        client.post(f"/api/pedidos/{pedido['id']}/enviar-cocina", headers=token_mozo)
        url = f"/api/pedidos/{pedido['id']}/estado"
        for estado, cabecera in (("EN_PREPARACION", token_cocina), ("LISTO", token_cocina), ("ENTREGADO", token_mozo)):
            assert client.patch(url, headers=cabecera, json={"estado": estado}).status_code == 200
        return pedido

    def test_cierra_con_un_pago_presencial_por_pedido_y_libera_la_mesa(
        self, client, session, mesa, platillo_visible, token_mozo, token_cocina
    ):
        cuenta = _abrir(client, token_mozo, mesa.id).get_json()
        p1 = self._entregado(client, token_mozo, token_cocina, cuenta["id"], platillo_visible.id)
        p2 = self._entregado(client, token_mozo, token_cocina, cuenta["id"], platillo_visible.id)

        respuesta = client.post(f"/api/cuentas/{cuenta['id']}/cierre", headers=token_mozo, json={"metodo": "TARJETA"})
        assert respuesta.status_code == 200 and respuesta.get_json()["total"] == 77.0

        session.expire_all()
        pagos = Pago.query.filter_by(cuenta_id=cuenta["id"]).order_by(Pago.id).all()
        assert [p.pedido_id for p in pagos] == [p1["id"], p2["id"]]
        assert all(p.canal == "PRESENCIAL" and p.metodo == "TARJETA" and p.estado == "CONFIRMADO" for p in pagos)
        assert all(p.mp_payment_id is None and p.monto == Decimal("38.50") for p in pagos)
        assert all(session.get(Pedido, p["id"]).estado_pago == "CONFIRMADO" for p in (p1, p2))
        assert session.get(Cuenta, cuenta["id"]).estado == "CERRADA"
        assert session.get(Cuenta, cuenta["id"]).cerrada_at is not None
        assert session.get(Mesa, mesa.id).estado == "LIBRE"

    def test_comprobante_del_cobro_presencial_para_mozo_y_admin_de_la_sede(
        self, client, mesa, platillo_visible, token_mozo, token_mozo_sede2, token_cocina, token_recepcionista,
        token_admin_sede2,
    ):
        """RF-PAG-05/07: cada pedido cobrado en mesa tiene constancia JSON y PDF; el cierre la anuncia."""
        cuenta = _abrir(client, token_mozo, mesa.id).get_json()
        pedido = self._entregado(client, token_mozo, token_cocina, cuenta["id"], platillo_visible.id)
        cierre = client.post(f"/api/cuentas/{cuenta['id']}/cierre", headers=token_mozo, json={"metodo": "EFECTIVO"})
        assert cierre.get_json()["pedidos_cobrados"] == [{"id": pedido["id"], "codigo": pedido["codigo"]}]

        for cabecera in (token_mozo, token_recepcionista):
            respuesta = client.get(f"/api/pedidos/{pedido['id']}/comprobante", headers=cabecera)
            assert respuesta.status_code == 200
            cuerpo = respuesta.get_json()
            assert cuerpo["metodo_pago"] == "Efectivo" and cuerpo["modalidad"] == "En mesa"
            assert cuerpo["total"] == 38.5 and cuerpo["numero"].startswith("RA-")
            pdf = client.get(f"/api/pedidos/{pedido['id']}/comprobante.pdf", headers=cabecera)
            assert pdf.status_code == 200 and pdf.data.startswith(b"%PDF")

        # Aislamiento: otra sede, cocina y anónimos reciben el mismo 404 uniforme.
        for cabecera in (token_mozo_sede2, token_admin_sede2, token_cocina, {}):
            assert client.get(f"/api/pedidos/{pedido['id']}/comprobante", headers=cabecera).status_code == 404

    def test_el_mozo_no_ve_comprobantes_de_pedidos_que_no_son_de_mesa(
        self, client, session, pedido_pedidos, token_mozo
    ):
        pago = Pago(pedido_id=pedido_pedidos.id, metodo="TARJETA", canal="ONLINE", monto=38.5,
                    estado="CONFIRMADO", mp_payment_id="mp_mozo_x")
        session.add(pago)
        session.commit()
        assert client.get(f"/api/pedidos/{pedido_pedidos.id}/comprobante", headers=token_mozo).status_code == 404

    def test_no_cierra_con_pedidos_sin_entregar(self, client, mesa, platillo_visible, token_mozo):
        cuenta = _abrir(client, token_mozo, mesa.id).get_json()
        pedido = _pedido(client, token_mozo, cuenta["id"], platillo_visible.id).get_json()
        respuesta = client.post(f"/api/cuentas/{cuenta['id']}/cierre", headers=token_mozo, json={"metodo": "EFECTIVO"})
        assert respuesta.status_code == 409 and pedido["codigo"] in respuesta.get_json()["pedidos_pendientes"]

    def test_con_un_pedido_cancelado_solo_cobra_lo_entregado(
        self, client, mesa, platillo_visible, token_mozo, token_cocina
    ):
        cuenta = _abrir(client, token_mozo, mesa.id).get_json()
        cancelado = _pedido(client, token_mozo, cuenta["id"], platillo_visible.id).get_json()
        client.post(f"/api/pedidos/{cancelado['id']}/cancelar", headers=token_mozo)
        self._entregado(client, token_mozo, token_cocina, cuenta["id"], platillo_visible.id)
        respuesta = client.post(f"/api/cuentas/{cuenta['id']}/cierre", headers=token_mozo, json={"metodo": "EFECTIVO"})
        assert respuesta.status_code == 200 and respuesta.get_json()["total"] == 38.5
        assert Pago.query.filter_by(cuenta_id=cuenta["id"]).count() == 1

    def test_metodo_invalido_y_cuenta_ya_cerrada(self, client, mesa, token_mozo):
        cuenta = _abrir(client, token_mozo, mesa.id).get_json()
        url = f"/api/cuentas/{cuenta['id']}/cierre"
        assert client.post(url, headers=token_mozo, json={"metodo": "YAPE"}).status_code == 400
        assert client.post(url, headers=token_mozo, json={"metodo": "EFECTIVO"}).status_code == 200
        assert client.post(url, headers=token_mozo, json={"metodo": "EFECTIVO"}).status_code == 409

    def test_se_publica_cuenta_cerrada_tras_el_commit(self, client, mesa, token_mozo):
        from app.core.events import subscribe

        recibidos = []
        retirar = subscribe("cuenta_cerrada", recibidos.append)
        try:
            cuenta = _abrir(client, token_mozo, mesa.id).get_json()
            client.post(f"/api/cuentas/{cuenta['id']}/cierre", headers=token_mozo, json={"metodo": "EFECTIVO"})
        finally:
            retirar()
        assert len(recibidos) == 1 and recibidos[0]["cuenta_id"] == cuenta["id"]
        assert recibidos[0]["usuario_id"] is None  # anónimo: sin puntos (RN-23)


class TestListadoYLiberacion:
    def test_el_mozo_lista_solo_sus_cuentas_y_el_admin_las_de_su_sede(
        self, client, mesa, mesa_romantica, token_mozo, token_mozo2, token_recepcionista, token_admin_sede2
    ):
        _abrir(client, token_mozo, mesa.id)
        _abrir(client, token_mozo2, mesa_romantica.id)
        propias = client.get("/api/cuentas?estado=ABIERTA", headers=token_mozo).get_json()
        assert len(propias) == 1
        assert len(client.get("/api/cuentas?estado=ABIERTA", headers=token_recepcionista).get_json()) == 2
        assert client.get("/api/cuentas", headers=token_admin_sede2).get_json() == []
        assert client.get("/api/cuentas?estado=X", headers=token_mozo).status_code == 400

    def test_salon_muestra_estado_y_cuenta_de_cada_mesa(self, client, mesa, token_mozo, token_recepcionista, token_cocina):
        _abrir(client, token_mozo, mesa.id)
        mesas = client.get("/api/mesas/salon", headers=token_mozo).get_json()
        fila = next(m for m in mesas if m["id"] == mesa.id)
        assert fila["estado"] == "OCUPADA" and fila["cuenta"]["total"] == 0
        assert client.get("/api/mesas/salon", headers=token_recepcionista).status_code == 200
        assert client.get("/api/mesas/salon", headers=token_cocina).status_code == 403

    def test_liberar_mesa_con_cuenta_abierta_da_409(self, client, mesa, token_mozo):
        _abrir(client, token_mozo, mesa.id)
        assert client.post(f"/api/mesas/{mesa.id}/liberar", headers=token_mozo).status_code == 409

    def test_liberar_mesa_ocupada_sin_cuenta(self, client, session, mesa, token_mozo, token_recepcionista):
        assert client.post(f"/api/mesas/{mesa.id}/liberar", headers=token_mozo).status_code == 409  # libre
        session.get(Mesa, mesa.id).estado = "OCUPADA"
        session.commit()
        respuesta = client.post(f"/api/mesas/{mesa.id}/liberar", headers=token_recepcionista)
        assert respuesta.status_code == 200 and respuesta.get_json()["estado"] == "LIBRE"

    def test_liberar_mesa_de_otra_sede_da_404(self, client, mesa, token_mozo_sede2):
        assert client.post(f"/api/mesas/{mesa.id}/liberar", headers=token_mozo_sede2).status_code == 404


class TestAuditoria:
    def test_las_acciones_del_mozo_quedan_en_la_auditoria(self, client, mesa, token_mozo, token_admin):
        cuenta = _abrir(client, token_mozo, mesa.id).get_json()
        client.post(f"/api/cuentas/{cuenta['id']}/cierre", headers=token_mozo, json={"metodo": "EFECTIVO"})
        cuerpo = client.get("/api/admin/auditoria", headers=token_admin).get_json()
        filas = cuerpo.get("items", cuerpo) if isinstance(cuerpo, dict) else cuerpo
        acciones = {(f["accion"], f["entidad"]) for f in filas}
        assert ("CREAR", "cuentas") in acciones and ("EDITAR", "cuentas") in acciones
