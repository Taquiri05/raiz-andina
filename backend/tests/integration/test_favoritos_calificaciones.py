"""26b: favoritos (HU-15) y calificaciones (HU-16, RN-14)."""
import logging
from decimal import Decimal

import pytest

from app.core.domain.tiempo import ahora_columna
from app.models.calificacion import Calificacion
from app.models.detalle_pedido import DetallePedido
from app.models.favorito import Favorito
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.models.usuario import Usuario


def _put_fav(client, pid, cab):
    return client.put(f"/api/favoritos/{pid}", headers=cab)


def _del_fav(client, pid, cab):
    return client.delete(f"/api/favoritos/{pid}", headers=cab)


def _calificar(client, pid, cab, estrellas):
    return client.put(f"/api/platillos/{pid}/calificacion", headers=cab, json={"estrellas": estrellas})


def _carta(client, sede_id):
    return client.get(f"/api/categorias?sede_id={sede_id}").get_json()


def _en_carta(carta, pid):
    return next(p for c in carta for p in c["platillos"] if p["id"] == pid)


def _pedido(session, usuario_id, sede_id, producto_id, *, estado="ENTREGADO", estado_pago="CONFIRMADO", con_pago=None):
    pedido = Pedido(
        codigo=Pedido.generar_codigo(), sede_id=sede_id, usuario_id=usuario_id, modalidad="RECOJO", estado=estado,
        estado_pago=estado_pago, subtotal=10, descuento=0, costo_delivery=0, total=10, tiempo_estimado_min=15,
        estado_cambiado_at=ahora_columna(),
    )
    session.add(pedido)
    session.flush()
    session.add(DetallePedido(pedido_id=pedido.id, producto_id=producto_id, nombre_producto="x", cantidad=1, precio_unitario=10))
    if con_pago:
        session.add(Pago(pedido_id=pedido.id, metodo="TARJETA", monto=Decimal("10"), estado=con_pago, mp_payment_id=f"mp_{pedido.id}_{con_pago}"))
    session.commit()
    return pedido.id


def _cliente_extra(session, n):
    u = Usuario(nombre=f"Cliente {n}", email=f"extra{n}@prueba.com", rol="CLIENTE", activo=True)
    u.set_password("Cliente123!")
    session.add(u)
    session.commit()
    return u.id


# ====================================================================================================== favoritos
class TestFavoritos:
    def test_marcar_y_quitar_son_idempotentes(self, client, session, platillo_visible, usuario_cliente, token_cliente):
        for _ in range(2):  # dos PUT seguidos
            r = _put_fav(client, platillo_visible.id, token_cliente)
            assert r.status_code == 200 and r.get_json() == {"producto_id": platillo_visible.id, "favorito": True}
        assert Favorito.query.filter_by(usuario_id=usuario_cliente.id).count() == 1
        for _ in range(2):  # dos DELETE seguidos
            r = _del_fav(client, platillo_visible.id, token_cliente)
            assert r.status_code == 200 and r.get_json()["favorito"] is False
        assert Favorito.query.count() == 0

    def test_producto_inexistente_404(self, client, token_cliente):
        assert _put_fav(client, 999999, token_cliente).status_code == 404
        assert _del_fav(client, 999999, token_cliente).status_code == 404

    def test_solo_el_cliente_con_sesion(self, client, platillo_visible, sede_demo, token_recepcionista, token_admin, token_cocina, token_mozo):
        for hacer in (lambda c: _put_fav(client, platillo_visible.id, c), lambda c: _del_fav(client, platillo_visible.id, c),
                      lambda c: client.get(f"/api/favoritos?sede_id={sede_demo.id}", headers=c)):
            assert hacer({}).status_code == 401  # invitado
            for cab in (token_recepcionista, token_admin, token_cocina, token_mozo):
                assert hacer(cab).status_code == 403
        assert Favorito.query.count() == 0

    def test_la_lista_se_filtra_por_la_sede_activa_y_trae_la_disponibilidad(
        self, client, platillo_visible, platillo_otra_sede, sede_demo, sede_otra, token_cliente, token_recepcionista
    ):
        _put_fav(client, platillo_visible.id, token_cliente)
        _put_fav(client, platillo_otra_sede.id, token_cliente)  # de otra sede: se puede marcar
        lista = client.get(f"/api/favoritos?sede_id={sede_demo.id}", headers=token_cliente).get_json()
        assert [p["id"] for p in lista] == [platillo_visible.id] and lista[0]["disponible"] is True
        assert [p["id"] for p in client.get(f"/api/favoritos?sede_id={sede_otra.id}", headers=token_cliente).get_json()] == [platillo_otra_sede.id]
        client.patch(f"/api/platillos/{platillo_visible.id}/agotado", headers=token_recepcionista, json={"agotado_manual": True})
        lista = client.get(f"/api/favoritos?sede_id={sede_demo.id}", headers=token_cliente).get_json()
        assert lista[0]["disponible"] is False  # se muestra «Agotado», no se oculta
        client.patch(f"/api/platillos/{platillo_visible.id}/estado", headers=token_recepcionista, json={"activo": False})
        assert client.get(f"/api/favoritos?sede_id={sede_demo.id}", headers=token_cliente).get_json() == []

    def test_exige_la_sede(self, client, token_cliente):
        r = client.get("/api/favoritos", headers=token_cliente)
        assert r.status_code == 422 and r.get_json()["codigo"] == "SEDE_REQUERIDA"

    def test_nunca_se_ven_los_favoritos_de_otro_usuario(self, client, platillo_visible, sede_demo, token_cliente, token_cliente2):
        _put_fav(client, platillo_visible.id, token_cliente)
        assert client.get(f"/api/favoritos?sede_id={sede_demo.id}", headers=token_cliente2).get_json() == []
        assert _del_fav(client, platillo_visible.id, token_cliente2).status_code == 200  # no quita el de otro
        assert len(client.get(f"/api/favoritos?sede_id={sede_demo.id}", headers=token_cliente).get_json()) == 1

    def test_la_carta_cacheada_no_incluye_favoritos(self, client, platillo_visible, sede_demo, token_cliente):
        _put_fav(client, platillo_visible.id, token_cliente)
        carta = _carta(client, sede_demo.id)
        assert "favorito" not in str(carta).lower()
        assert "favorito" not in str(client.get(f"/api/categorias?sede_id={sede_demo.id}", headers=token_cliente).get_json()).lower()


# ================================================================================================= calificaciones
class TestCalificaciones:
    def test_sin_pedido_no_puede(self, client, session, platillo_visible, token_cliente):
        r = _calificar(client, platillo_visible.id, token_cliente, 5)
        assert r.status_code == 403 and r.get_json()["codigo"] == "CALIFICACION_NO_PERMITIDA"
        assert Calificacion.query.count() == 0

    @pytest.mark.parametrize("estado", ["RECIBIDO", "EN_PREPARACION", "LISTO", "CANCELADO"])
    def test_un_pedido_que_no_esta_entregado_no_habilita(self, client, session, platillo_visible, sede_demo, usuario_cliente, token_cliente, estado):
        _pedido(session, usuario_cliente.id, sede_demo.id, platillo_visible.id, estado=estado)
        assert _calificar(client, platillo_visible.id, token_cliente, 4).status_code == 403
        assert Calificacion.query.count() == 0

    def test_entregado_con_pago_reembolsado_no_habilita(self, client, session, platillo_visible, sede_demo, usuario_cliente, token_cliente):
        _pedido(session, usuario_cliente.id, sede_demo.id, platillo_visible.id, estado_pago="REEMBOLSADO", con_pago="REEMBOLSADO")
        assert _calificar(client, platillo_visible.id, token_cliente, 4).status_code == 403

    def test_basta_un_pedido_entregado_no_reembolsado_aunque_otro_si_lo_este(self, client, session, platillo_visible, sede_demo, usuario_cliente, token_cliente):
        _pedido(session, usuario_cliente.id, sede_demo.id, platillo_visible.id, estado_pago="REEMBOLSADO", con_pago="REEMBOLSADO")
        _pedido(session, usuario_cliente.id, sede_demo.id, platillo_visible.id, con_pago="CONFIRMADO")
        assert _calificar(client, platillo_visible.id, token_cliente, 4).status_code == 200

    def test_el_pedido_de_un_invitado_o_de_otro_cliente_no_habilita(self, client, session, platillo_visible, sede_demo, token_cliente):
        _pedido(session, None, sede_demo.id, platillo_visible.id)  # invitado (y también el caso EN_MESA, sin usuario_id)
        _pedido(session, _cliente_extra(session, 1), sede_demo.id, platillo_visible.id)  # de otro cliente
        assert _calificar(client, platillo_visible.id, token_cliente, 4).status_code == 403

    def test_solo_se_califica_lo_que_el_pedido_contiene(self, client, session, platillo_visible, platillo_otra_sede, sede_demo, usuario_cliente, token_cliente):
        _pedido(session, usuario_cliente.id, sede_demo.id, platillo_visible.id)
        assert _calificar(client, platillo_otra_sede.id, token_cliente, 5).status_code == 403
        assert _calificar(client, platillo_visible.id, token_cliente, 5).status_code == 200

    def test_la_segunda_calificacion_actualiza_una_sola_fila(self, client, session, platillo_visible, sede_demo, usuario_cliente, token_cliente):
        _pedido(session, usuario_cliente.id, sede_demo.id, platillo_visible.id)
        assert _calificar(client, platillo_visible.id, token_cliente, 5).get_json() == \
            {"producto_id": platillo_visible.id, "estrellas": 5, "promedio": 5.0, "total": 1}
        assert _calificar(client, platillo_visible.id, token_cliente, 2).get_json()["promedio"] == 2.0
        session.expire_all()
        filas = Calificacion.query.filter_by(usuario_id=usuario_cliente.id).all()
        assert len(filas) == 1 and filas[0].estrellas == 2

    @pytest.mark.parametrize("valor", [0, 6, -1, "5", 4.5, 4.0, True, None, [5]])
    def test_estrellas_fuera_de_rango_o_de_otro_tipo_422(self, client, session, platillo_visible, sede_demo, usuario_cliente, token_cliente, valor):
        _pedido(session, usuario_cliente.id, sede_demo.id, platillo_visible.id)
        r = _calificar(client, platillo_visible.id, token_cliente, valor)
        assert r.status_code == 422 and r.get_json()["codigo"] == "ESTRELLAS_INVALIDAS"
        assert client.put(f"/api/platillos/{platillo_visible.id}/calificacion", headers=token_cliente).status_code == 422
        assert Calificacion.query.count() == 0

    def test_producto_inexistente_404(self, client, token_cliente):
        assert _calificar(client, 999999, token_cliente, 5).status_code == 404

    def test_invitado_y_personal_no_pueden(self, client, platillo_visible, token_recepcionista, token_admin, token_cocina, token_mozo):
        assert _calificar(client, platillo_visible.id, {}, 5).status_code == 401
        for cab in (token_recepcionista, token_admin, token_cocina, token_mozo):
            assert _calificar(client, platillo_visible.id, cab, 5).status_code == 403

    def test_promedio_y_total_con_varios_usuarios_y_la_cache_se_invalida(
        self, client, session, platillo_visible, sede_demo, usuario_cliente, token_cliente, token_cliente2
    ):
        otro = Usuario.query.filter_by(email="otro.cliente@prueba.com").one().id
        _pedido(session, usuario_cliente.id, sede_demo.id, platillo_visible.id)
        _pedido(session, otro, sede_demo.id, platillo_visible.id)
        antes = _en_carta(_carta(client, sede_demo.id), platillo_visible.id)
        assert (antes["calificacion_promedio"], antes["calificacion_total"]) == (0.0, 0)
        _carta(client, sede_demo.id)  # segunda lectura: desde la caché
        _calificar(client, platillo_visible.id, token_cliente, 5)
        _calificar(client, platillo_visible.id, token_cliente2, 4)
        despues = _en_carta(_carta(client, sede_demo.id), platillo_visible.id)
        assert (despues["calificacion_promedio"], despues["calificacion_total"]) == (4.5, 2)
        _calificar(client, platillo_visible.id, token_cliente2, 5)  # actualizar también invalida
        assert _en_carta(_carta(client, sede_demo.id), platillo_visible.id)["calificacion_promedio"] == 5.0

    def test_el_promedio_se_redondea_a_un_decimal_hacia_arriba_en_la_mitad(self, session, platillo_visible):
        for n, est in enumerate((2, 2, 2, 3), start=10):  # 2.25 -> 2.3
            session.add(Calificacion(usuario_id=_cliente_extra(session, n), producto_id=platillo_visible.id, estrellas=est))
        session.commit()
        assert Calificacion.resumen([platillo_visible.id]) == {platillo_visible.id: (2.3, 4)}

    def test_si_el_pedido_se_reembolsa_despues_la_calificacion_existente_se_conserva(
        self, client, session, platillo_visible, sede_demo, usuario_cliente, token_cliente
    ):
        pedido_id = _pedido(session, usuario_cliente.id, sede_demo.id, platillo_visible.id, con_pago="CONFIRMADO")
        assert _calificar(client, platillo_visible.id, token_cliente, 4).status_code == 200
        pedido = session.get(Pedido, pedido_id)
        pedido.estado_pago = "REEMBOLSADO"
        session.query(Pago).filter_by(pedido_id=pedido_id).update({"estado": "REEMBOLSADO"})
        session.commit()
        assert Calificacion.query.count() == 1  # se conserva
        assert _en_carta(_carta(client, sede_demo.id), platillo_visible.id)["calificacion_total"] == 1
        assert _calificar(client, platillo_visible.id, token_cliente, 1).status_code == 403  # pero ya no puede cambiarla

    def test_mis_calificaciones_dice_que_puede_calificar_y_que_ya_califico(
        self, client, session, platillo_visible, platillo_otra_sede, sede_demo, usuario_cliente, token_cliente
    ):
        vacio = client.get(f"/api/calificaciones/mias?sede_id={sede_demo.id}", headers=token_cliente).get_json()
        assert vacio == {"calificables": [], "mias": {}}
        _pedido(session, usuario_cliente.id, sede_demo.id, platillo_visible.id)
        _calificar(client, platillo_visible.id, token_cliente, 3)
        r = client.get(f"/api/calificaciones/mias?sede_id={sede_demo.id}", headers=token_cliente).get_json()
        assert r == {"calificables": [platillo_visible.id], "mias": {str(platillo_visible.id): 3}}
        assert client.get("/api/calificaciones/mias", headers=token_cliente).status_code == 422
        assert client.get(f"/api/calificaciones/mias?sede_id={sede_demo.id}").status_code == 401

    def test_sin_tokens_en_los_registros(self, client, platillo_visible, token_cliente, caplog):
        with caplog.at_level(logging.DEBUG):
            _put_fav(client, platillo_visible.id, token_cliente)
            _calificar(client, platillo_visible.id, token_cliente, 5)
        assert token_cliente["Authorization"].split()[-1] not in caplog.text
