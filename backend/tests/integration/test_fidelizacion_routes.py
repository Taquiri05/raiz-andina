"""Endpoints de Fidelización del cliente: cuenta, historial, catálogo, canje y cupones."""
from datetime import timedelta
from decimal import Decimal

import pytest

from app.core.domain.tiempo import ahora_columna
from app.models.fidelizacion import CatalogoCupon, CuentaFidelizacion, Cupon, MovimientoPuntos
from app.models.usuario import Usuario

BASE = "/api/fidelizacion"


@pytest.fixture
def catalogo(session):
    items = [
        CatalogoCupon(nombre="S/ 10", puntos_requeridos=100, tipo_descuento="MONTO", valor=Decimal("10"),
                      monto_minimo_pedido=Decimal("30"), vigencia_dias=30, nivel_minimo="BRONCE", activo=True),
        CatalogoCupon(nombre="20 % Oro", puntos_requeridos=200, tipo_descuento="PORCENTAJE", valor=Decimal("20"),
                      monto_minimo_pedido=Decimal("0"), vigencia_dias=30, nivel_minimo="ORO", activo=True),
        CatalogoCupon(nombre="Apagado", puntos_requeridos=10, tipo_descuento="MONTO", valor=Decimal("1"),
                      monto_minimo_pedido=Decimal("0"), vigencia_dias=5, nivel_minimo="BRONCE", activo=False),
    ]
    session.add_all(items)
    session.commit()
    return [i.id for i in items]


def _dar_puntos(session, email, saldo, nivel="BRONCE"):
    usuario = Usuario.query.filter_by(email=email).one()
    session.add(CuentaFidelizacion(usuario_id=usuario.id, saldo_puntos=saldo, puntos_12_meses=saldo,
                                   nivel=nivel, updated_at=ahora_columna()))
    session.commit()
    return usuario.id


class TestAutorizacion:
    @pytest.mark.parametrize("metodo,ruta", [
        ("get", "/mi-cuenta"), ("get", "/movimientos"), ("get", "/catalogo"), ("get", "/cupones"),
        ("post", "/canjes"), ("post", "/cupones/validar"),
    ])
    def test_sin_token_401_y_otros_roles_403(self, client, token_recepcionista, token_admin, token_cocina, ruta, metodo):
        llamar = getattr(client, metodo)
        assert llamar(BASE + ruta).status_code == 401
        for cabecera in (token_recepcionista, token_admin, token_cocina):
            assert llamar(BASE + ruta, headers=cabecera).status_code == 403


class TestMiCuenta:
    def test_cliente_nuevo_es_bronce_con_cero_puntos(self, client, token_cliente):
        cuerpo = client.get(f"{BASE}/mi-cuenta", headers=token_cliente).get_json()
        assert cuerpo["saldo_puntos"] == 0 and cuerpo["nivel"] == "BRONCE"
        assert cuerpo["siguiente_nivel"] == "PLATA" and cuerpo["puntos_faltantes"] == 500

    def test_muestra_saldo_nivel_e_historial_solo_propios(self, client, session, token_cliente, token_cliente2):
        usuario_id = _dar_puntos(session, "cliente@prueba.com", 620, "PLATA")
        session.add(MovimientoPuntos(usuario_id=usuario_id, tipo="GANADO", puntos=620, descripcion="Pedido",
                                     created_at=ahora_columna()))
        session.commit()
        propia = client.get(f"{BASE}/mi-cuenta", headers=token_cliente).get_json()
        assert propia["saldo_puntos"] == 620 and propia["nivel"] == "PLATA" and propia["multiplicador"] == 1.25
        hist = client.get(f"{BASE}/movimientos", headers=token_cliente).get_json()
        assert hist["total"] == 1 and hist["items"][0]["puntos"] == 620
        ajeno = client.get(f"{BASE}/movimientos", headers=token_cliente2).get_json()
        assert ajeno["total"] == 0 and ajeno["items"] == []
        assert client.get(f"{BASE}/mi-cuenta", headers=token_cliente2).get_json()["saldo_puntos"] == 0

    def test_el_historial_se_pagina(self, client, session, token_cliente):
        usuario_id = _dar_puntos(session, "cliente@prueba.com", 0)
        for i in range(12):
            session.add(MovimientoPuntos(usuario_id=usuario_id, tipo="AJUSTE", puntos=1,
                                         created_at=ahora_columna() + timedelta(seconds=i)))
        session.commit()
        pagina = client.get(f"{BASE}/movimientos?por_pagina=5&pagina=3", headers=token_cliente).get_json()
        assert len(pagina["items"]) == 2 and pagina["paginas"] == 3 and pagina["total"] == 12


class TestCatalogoYCanje:
    def test_el_catalogo_solo_lista_activos_y_explica_lo_no_canjeable(self, client, session, token_cliente, catalogo):
        _dar_puntos(session, "cliente@prueba.com", 150)
        lista = client.get(f"{BASE}/catalogo", headers=token_cliente).get_json()
        assert [i["nombre"] for i in lista] == ["S/ 10", "20 % Oro"]
        assert lista[0]["canjeable"] is True and lista[1]["canjeable"] is False and "Oro" in lista[1]["motivo"]

    def test_canjear_descuenta_puntos_y_entrega_cupon_con_vencimiento(self, client, session, token_cliente, catalogo):
        usuario_id = _dar_puntos(session, "cliente@prueba.com", 150)
        respuesta = client.post(f"{BASE}/canjes", headers=token_cliente, json={"catalogo_id": catalogo[0]})
        assert respuesta.status_code == 201
        cuerpo = respuesta.get_json()
        assert cuerpo["saldo_puntos"] == 50 and cuerpo["cupon"]["estado"] == "DISPONIBLE" and cuerpo["cupon"]["vence_at"]
        session.expire_all()
        assert session.get(CuentaFidelizacion, usuario_id).saldo_puntos == 50
        mov = MovimientoPuntos.query.filter_by(usuario_id=usuario_id, tipo="CANJEADO").one()
        assert mov.puntos == -100 and mov.cupon_id is not None
        propios = client.get(f"{BASE}/cupones", headers=token_cliente).get_json()
        assert [c["codigo"] for c in propios] == [cuerpo["cupon"]["codigo"]]

    def test_no_canjea_sin_saldo_ni_bajo_el_nivel_ni_inactivo_ni_inexistente(self, client, session, token_cliente, catalogo):
        _dar_puntos(session, "cliente@prueba.com", 99)
        assert client.post(f"{BASE}/canjes", headers=token_cliente, json={"catalogo_id": catalogo[0]}).status_code == 409
        assert client.post(f"{BASE}/canjes", headers=token_cliente, json={"catalogo_id": catalogo[1]}).status_code == 403
        assert client.post(f"{BASE}/canjes", headers=token_cliente, json={"catalogo_id": catalogo[2]}).status_code == 409
        assert client.post(f"{BASE}/canjes", headers=token_cliente, json={"catalogo_id": 9999}).status_code == 404
        assert client.post(f"{BASE}/canjes", headers=token_cliente, json={}).status_code == 400
        assert Cupon.query.count() == 0

    def test_el_nivel_minimo_se_respeta_aunque_alcance_el_saldo(self, client, session, token_cliente, catalogo):
        _dar_puntos(session, "cliente@prueba.com", 5000, "BRONCE")
        assert client.post(f"{BASE}/canjes", headers=token_cliente, json={"catalogo_id": catalogo[1]}).status_code == 403

    def test_un_cliente_sin_puntos_no_puede_canjear(self, client, token_cliente, catalogo):
        assert client.post(f"{BASE}/canjes", headers=token_cliente, json={"catalogo_id": catalogo[0]}).status_code == 409


class TestValidarCupon:
    def _cupon(self, client, session, token, catalogo, correo="cliente@prueba.com"):
        _dar_puntos(session, correo, 500)
        return client.post(f"{BASE}/canjes", headers=token, json={"catalogo_id": catalogo[0]}).get_json()["cupon"]["codigo"]

    def test_valida_y_calcula_el_descuento_sin_consumir_el_cupon(self, client, session, token_cliente, catalogo):
        codigo = self._cupon(client, session, token_cliente, catalogo)
        respuesta = client.post(f"{BASE}/cupones/validar", headers=token_cliente, json={"codigo": codigo, "subtotal": "50.00"})
        assert respuesta.status_code == 200 and respuesta.get_json()["descuento"] == 10.0
        assert Cupon.query.filter_by(codigo=codigo).one().estado == "DISPONIBLE"

    def test_respeta_el_monto_minimo_y_oculta_cupones_ajenos(self, client, session, token_cliente, token_cliente2, catalogo):
        codigo = self._cupon(client, session, token_cliente, catalogo)
        assert client.post(f"{BASE}/cupones/validar", headers=token_cliente,
                           json={"codigo": codigo, "subtotal": "20"}).status_code == 422
        ajeno = client.post(f"{BASE}/cupones/validar", headers=token_cliente2, json={"codigo": codigo, "subtotal": "50"})
        assert ajeno.status_code == 404
        assert client.get(f"{BASE}/cupones", headers=token_cliente2).get_json() == []

    def test_cupon_vencido_o_usado_se_rechaza(self, client, session, token_cliente, catalogo):
        codigo = self._cupon(client, session, token_cliente, catalogo)
        cupon = Cupon.query.filter_by(codigo=codigo).one()
        cupon.vence_at = ahora_columna() - timedelta(minutes=1)
        session.commit()
        assert client.post(f"{BASE}/cupones/validar", headers=token_cliente,
                           json={"codigo": codigo, "subtotal": "50"}).status_code == 409
        assert client.get(f"{BASE}/cupones?estado=VENCIDO", headers=token_cliente).get_json()[0]["estado"] == "VENCIDO"
        cupon.vence_at = ahora_columna() + timedelta(days=1)
        cupon.estado = "USADO"
        session.commit()
        assert client.post(f"{BASE}/cupones/validar", headers=token_cliente,
                           json={"codigo": codigo, "subtotal": "50"}).status_code == 409
        assert client.get(f"{BASE}/cupones?estado=BASURA", headers=token_cliente).status_code == 400
