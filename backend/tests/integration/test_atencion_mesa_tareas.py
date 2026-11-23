"""Atención en mesa frente a reservas y tareas periódicas (RN-03, RN-20, RN-21, RF-PED-11)."""
from datetime import timedelta
from decimal import Decimal

import pytest

from app.core.domain.tiempo import ahora_columna
from app.jobs.pedido_jobs import alertar_pedidos_demorados, cancelar_pedidos_pago_vencido
from app.models.cuenta import Cuenta
from app.models.mesa import Mesa
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.models.reserva import Reserva
from app.models.usuario import Usuario
from app.modules.atencion_mesa.presentation.jobs import reconciliar_mesas


pytestmark = pytest.mark.usefixtures("reloj_13h")


@pytest.fixture
def mesa(session, mesa_familiar):
    return session.get(Mesa, mesa_familiar.id)


def _reserva(session, mesa, *, estado, minutos, codigo):
    ahora = ahora_columna()
    reserva = Reserva(
        cliente_nombre="Cliente Reserva", cliente_contacto="987654321", fecha=ahora.date(),
        hora=(ahora + timedelta(minutes=minutos)).time().replace(microsecond=0), num_personas=4,
        tipo_ocasion="familiar", estado=estado, codigo_confirmacion=codigo,
        mesa_id=mesa.id, sede_id=mesa.sede_id,
    )
    session.add(reserva)
    session.commit()
    return reserva


def _abrir(client, token, mesa_id, **extra):
    return client.post("/api/cuentas", headers=token, json={"mesa_id": mesa_id, **extra})


class TestReservasYAbrirCuenta:
    def test_reserva_confirmada_en_los_proximos_90_min_avisa_sin_bloquear(self, client, session, mesa, token_mozo):
        _reserva(session, mesa, estado="confirmada", minutos=45, codigo="POLL-MESA1")
        aviso = _abrir(client, token_mozo, mesa.id)
        assert aviso.status_code == 409
        cuerpo = aviso.get_json()
        assert cuerpo["codigo"] == "aviso_reserva_proxima" and cuerpo["requiere_confirmacion"] is True
        assert cuerpo["reserva"]["hora"]
        assert Cuenta.query.count() == 0

        confirmada = _abrir(client, token_mozo, mesa.id, confirmar_aviso_reserva=True)
        assert confirmada.status_code == 201

    def test_reserva_lejana_no_avisa(self, client, session, mesa, token_mozo):
        _reserva(session, mesa, estado="confirmada", minutos=200, codigo="POLL-MESA2")
        assert _abrir(client, token_mozo, mesa.id).status_code == 201

    def test_reserva_asistio_bloquea_y_la_cuenta_se_abre_desde_ella(self, client, session, mesa, token_mozo, token_recepcionista):
        reserva = _reserva(session, mesa, estado="confirmada", minutos=-5, codigo="POLL-MESA3")
        client.post(f"/api/reservas/{reserva.id}/asistio", headers=token_recepcionista)
        bloqueada = _abrir(client, token_mozo, mesa.id)
        assert bloqueada.status_code == 409 and bloqueada.get_json()["codigo"] == "reserva_asistio_pendiente"

        cuenta = _abrir(client, token_mozo, mesa.id, reserva_id=reserva.id)
        assert cuenta.status_code == 201 and cuenta.get_json()["reserva_id"] == reserva.id
        # La reserva ya tiene cuenta: no se puede abrir otra desde ella.
        assert _abrir(client, token_mozo, mesa.id, reserva_id=reserva.id).status_code == 409

    def test_cerrar_la_cuenta_completa_la_reserva(self, client, session, mesa, token_mozo, token_recepcionista):
        reserva = _reserva(session, mesa, estado="confirmada", minutos=-5, codigo="POLL-MESA4")
        client.post(f"/api/reservas/{reserva.id}/asistio", headers=token_recepcionista)
        cuenta = _abrir(client, token_mozo, mesa.id, reserva_id=reserva.id).get_json()
        client.post(f"/api/cuentas/{cuenta['id']}/cierre", headers=token_mozo, json={"metodo": "EFECTIVO"})
        session.expire_all()
        assert session.get(Reserva, reserva.id).estado == "completada"
        assert session.get(Mesa, mesa.id).estado == "LIBRE"

    def test_reserva_de_otra_mesa_o_sin_asistir_se_rechaza(self, client, session, mesa, mesa_romantica, token_mozo):
        otra = _reserva(session, mesa_romantica, estado="asistio", minutos=-5, codigo="POLL-MESA5")
        assert _abrir(client, token_mozo, mesa.id, reserva_id=otra.id).status_code == 404
        sin_asistir = _reserva(session, mesa, estado="confirmada", minutos=-5, codigo="POLL-MESA6")
        assert _abrir(client, token_mozo, mesa.id, reserva_id=sin_asistir.id).status_code == 422

    def test_asistir_con_la_mesa_ocupada_por_una_cuenta_da_409(self, client, session, mesa, token_mozo, token_recepcionista):
        _abrir(client, token_mozo, mesa.id)
        reserva = _reserva(session, mesa, estado="confirmada", minutos=-5, codigo="POLL-MESA7")
        assert client.post(f"/api/reservas/{reserva.id}/asistio", headers=token_recepcionista).status_code == 409


class TestTareaDeMesas:
    def test_reserva_asistio_sin_cuenta_libera_la_mesa_tras_su_hora_de_fin(self, client, session, mesa, token_recepcionista):
        reserva = _reserva(session, mesa, estado="confirmada", minutos=-5, codigo="POLL-TAREA1")
        client.post(f"/api/reservas/{reserva.id}/asistio", headers=token_recepcionista)
        assert reconciliar_mesas() == 0  # aún dentro de los 90 min
        session.expire_all()
        assert session.get(Mesa, mesa.id).estado == "OCUPADA"

        session.get(Reserva, reserva.id).hora = (ahora_columna() - timedelta(minutes=100)).time()
        session.commit()
        assert reconciliar_mesas() == 1
        session.expire_all()
        assert session.get(Mesa, mesa.id).estado == "LIBRE"
        assert session.get(Reserva, reserva.id).estado == "completada"

    def test_con_cuenta_abierta_la_mesa_no_se_libera(self, client, session, mesa, token_mozo):
        _abrir(client, token_mozo, mesa.id)
        assert reconciliar_mesas() == 0
        session.expire_all()
        assert session.get(Mesa, mesa.id).estado == "OCUPADA"

    def test_marca_reservada_y_vuelve_a_libre_si_se_cancela(self, session, mesa):
        reserva = _reserva(session, mesa, estado="confirmada", minutos=30, codigo="POLL-TAREA2")
        reconciliar_mesas()
        session.expire_all()
        assert session.get(Mesa, mesa.id).estado == "RESERVADA"
        session.get(Reserva, reserva.id).estado = "cancelada"
        session.commit()
        reconciliar_mesas()
        session.expire_all()
        assert session.get(Mesa, mesa.id).estado == "LIBRE"


class TestExclusionesDelPedidoEnMesa:
    def _pedido_en_mesa(self, client, token_mozo, mesa, producto):
        cuenta = _abrir(client, token_mozo, mesa.id).get_json()
        pedido = client.post(
            f"/api/cuentas/{cuenta['id']}/pedidos", headers=token_mozo,
            json={"items": [{"producto_id": producto.id, "cantidad": 1}]},
        ).get_json()
        return cuenta, pedido

    def test_la_autocancelacion_por_falta_de_pago_no_toca_pedidos_en_mesa(
        self, client, session, mesa, platillo_visible, pedido_pedidos, token_mozo
    ):
        _, pedido = self._pedido_en_mesa(client, token_mozo, mesa, platillo_visible)
        antiguo = ahora_columna() - timedelta(minutes=120)
        session.get(Pedido, pedido["id"]).created_at = antiguo
        session.get(Pedido, pedido_pedidos.id).created_at = antiguo
        session.commit()

        assert cancelar_pedidos_pago_vencido() == 1  # solo el de delivery/recojo
        session.expire_all()
        assert session.get(Pedido, pedido["id"]).estado == "RECIBIDO"
        assert session.get(Pedido, pedido_pedidos.id).estado == "CANCELADO"

    def test_la_conciliacion_solo_consulta_pagos_online(self, session, mesa, pedido_pedidos, token_mozo):
        from app.modules.pagos.infrastructure.workflow_repositories import SqlAlchemyRepositorioPagosOperativo

        cuenta = Cuenta(sede_id=mesa.sede_id, mesa_id=mesa.id, mozo_id=Usuario.query.filter_by(rol="MOZO").one().id, estado="ABIERTA",
                        total=0, abierta_at=ahora_columna())
        session.add(cuenta)
        session.flush()
        antiguo = ahora_columna() - timedelta(minutes=30)
        online = Pago(pedido_id=pedido_pedidos.id, metodo="TARJETA", monto=Decimal("10"), estado="PENDIENTE",
                      mp_payment_id="mp-1", created_at=antiguo)
        presencial = Pago(pedido_id=pedido_pedidos.id, metodo="EFECTIVO", canal="PRESENCIAL", cuenta_id=cuenta.id,
                          monto=Decimal("10"), estado="CONFIRMADO", created_at=antiguo)
        session.add_all([online, presencial])
        session.commit()
        pendientes = SqlAlchemyRepositorioPagosOperativo(session).listar_pendientes_para_conciliar(
            ahora_columna(), 5
        )
        assert pendientes == [online.id]

    def test_la_alerta_de_demora_mide_desde_el_envio_a_cocina(
        self, client, session, mesa, platillo_visible, token_mozo
    ):
        cuenta, sin_enviar = self._pedido_en_mesa(client, token_mozo, mesa, platillo_visible)
        # Sin enviar a cocina, por viejo que sea, no alerta.
        session.get(Pedido, sin_enviar["id"]).estado_cambiado_at = ahora_columna() - timedelta(minutes=90)
        session.commit()
        assert alertar_pedidos_demorados() == 0

        enviado = client.post(
            f"/api/cuentas/{cuenta['id']}/pedidos", headers=token_mozo,
            json={"items": [{"producto_id": platillo_visible.id, "cantidad": 1}]},
        ).get_json()
        client.post(f"/api/pedidos/{enviado['id']}/enviar-cocina", headers=token_mozo)
        assert alertar_pedidos_demorados() == 0  # recién enviado
        hace = ahora_columna() - timedelta(minutes=20)
        fila = session.get(Pedido, enviado["id"])
        fila.enviado_cocina_at = hace
        fila.estado_cambiado_at = hace
        session.commit()
        assert alertar_pedidos_demorados() == 1
        assert alertar_pedidos_demorados() == 0


def test_la_base_exige_cuenta_para_un_pago_presencial(session, pedido_pedidos):
    from sqlalchemy.exc import IntegrityError

    session.add(Pago(pedido_id=pedido_pedidos.id, metodo="EFECTIVO", canal="PRESENCIAL", monto=Decimal("5"),
                     estado="CONFIRMADO"))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_la_base_exige_mesa_en_pedidos_en_mesa_y_sin_delivery(session, sede_demo):
    from sqlalchemy.exc import IntegrityError

    base = dict(codigo="RA-CHECK01", sede_id=sede_demo.id, estado="RECIBIDO", estado_pago="PENDIENTE",
                subtotal=1, total=1, descuento=0, costo_delivery=0, estado_cambiado_at=ahora_columna())
    session.add(Pedido(modalidad="EN_MESA", mesa_id=None, **base))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()
    session.add(Pedido(modalidad="RECOJO", mesa_id=1, **{**base, "codigo": "RA-CHECK02"}))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()
