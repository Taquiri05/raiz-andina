"""Contratos de seguridad del REST de seguimiento de pedidos (ESC-09)."""


class TestSeguimientoRestAutorizado:
    def test_invitado_requiere_token_y_no_recibe_hash(self, client, pedido_pedidos):
        url = f"/api/pedidos/estado/{pedido_pedidos.codigo}"

        sin_token = client.get(url)
        token_invalido = client.get(url, headers={"X-Seguimiento-Token": "invalido"})
        valido = client.get(
            url,
            headers={"X-Seguimiento-Token": pedido_pedidos.token_seguimiento},
        )

        assert sin_token.status_code == token_invalido.status_code == 404
        assert valido.status_code == 200
        assert "token_seguimiento" not in valido.get_json()
        assert "seguimiento_token_hash" not in valido.get_json()

    def test_cliente_autenticado_solo_consulta_su_pedido(
        self, client, pedido_pedidos_cliente, pedido_pedidos, token_cliente
    ):
        propio = client.get(
            f"/api/pedidos/estado/{pedido_pedidos_cliente.codigo}", headers=token_cliente
        )
        ajeno = client.get(f"/api/pedidos/estado/{pedido_pedidos.codigo}", headers=token_cliente)

        assert propio.status_code == 200
        assert ajeno.status_code == 404

    def test_creacion_guarda_solo_hash_del_token(
        self, client, sede_demo, platillo_visible
    ):
        respuesta = client.post(
            "/api/pedidos",
            json={
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": platillo_visible.id, "cantidad": 1}],
                "invitado_nombre": "Invitada",
                "invitado_telefono": "987654321",
                "invitado_email": "invitada@prueba.com",
            },
        )
        assert respuesta.status_code == 201
        datos = respuesta.get_json()
        assert datos["token_seguimiento"]

        with client.application.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(datos["id"])
            assert pedido.seguimiento_token_hash == Pedido.hash_token_seguimiento(
                datos["token_seguimiento"]
            )
