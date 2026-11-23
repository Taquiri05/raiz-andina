"""V18c: reglas de la devolución manual con dobles (sin base de datos)."""
from contextlib import contextmanager
from datetime import datetime

import pytest

from app.modules.pagos.application.devolucion_manual import RegistrarDevolucionManual
from app.modules.pagos.domain.reembolso import ErrorReembolso, devolucion_manual_disponible


class RelojFijo:
    def now(self):
        return datetime(2026, 11, 9, 12, 0, 0)


class RepoFalso:
    def __init__(self, pago, pedido):
        self.pago, self.pedido, self.marcados, self.orden = pago, pedido, [], []

    @contextmanager
    def transaccion(self):
        yield

    def sede_del_pago(self, pago_id):
        return self.pedido["sede_id"]

    def bloquear_pago(self, pago_id):
        self.orden.append("pago")
        return self.pago

    def bloquear_pedido(self, pedido_id):
        self.orden.append("pedido")
        return self.pedido

    def marcar_reembolsado(self, *args):
        self.marcados.append(args)

    def marcar_pedido_reembolsado(self, pedido_id):
        self.marcados.append(("pedido", pedido_id))


class CancelacionFalsa:
    def __init__(self):
        self.llamadas = []

    def cancelar(self, pedido_id, motivo, actor_id, revertir_stock):
        self.llamadas.append((pedido_id, motivo, actor_id, revertir_stock))
        return {"pedido_id": pedido_id, "estado": "CANCELADO"}


def _caso(*, canal="ONLINE", estado_pago="CONFIRMADO", metodo="PAGOEFECTIVO", estado="RECIBIDO", modalidad="RECOJO"):
    pago = {"id": 5, "pedido_id": 9, "estado": estado_pago, "canal": canal, "metodo": metodo, "monto": 20, "mp_payment_id": "x"}
    pedido = {"id": 9, "codigo": "RA-1", "sede_id": 1, "estado": estado, "modalidad": modalidad}
    repo, cancelacion, publicados, auditorias = RepoFalso(pago, pedido), CancelacionFalsa(), [], []
    caso = RegistrarDevolucionManual(
        repositorio=repo, clock=RelojFijo(), auditar=lambda *a, **k: auditorias.append(a), cancelacion=cancelacion,
        publicar=lambda nombre, datos: publicados.append((nombre, datos)),
    )
    return caso, repo, cancelacion, publicados, auditorias


def _ejecutar(caso):
    return caso.ejecutar(5, usuario_id=3, sede_alcance=None, motivo="m")


@pytest.mark.parametrize("kwargs,codigo", [
    ({"canal": "PRESENCIAL"}, "PAGO_NO_ENCONTRADO"),
    ({"modalidad": "EN_MESA"}, "PAGO_NO_ENCONTRADO"),
    ({"estado_pago": "PENDIENTE"}, "PAGO_NO_CONFIRMADO"),
    ({"estado_pago": "REEMBOLSADO"}, "YA_REEMBOLSADO"),
    ({"metodo": "TARJETA"}, "REEMBOLSO_AUTOMATICO_DISPONIBLE"),
    ({"metodo": "YAPE", "estado": "ENTREGADO"}, "REEMBOLSO_AUTOMATICO_DISPONIBLE"),
])
def test_rechazos_sin_ningun_efecto(kwargs, codigo):
    caso, repo, cancelacion, publicados, auditorias = _caso(**kwargs)
    with pytest.raises(ErrorReembolso) as error:
        _ejecutar(caso)
    assert error.value.codigo == codigo
    assert repo.marcados == [] and cancelacion.llamadas == [] and publicados == [] and auditorias == []


def test_bloquea_primero_el_pago_y_despues_el_pedido():
    caso, repo, *_ = _caso()
    _ejecutar(caso)
    assert repo.orden == ["pago", "pedido"]


@pytest.mark.parametrize("estado,revierte", [("RECIBIDO", True), ("EN_PREPARACION", False), ("LISTO", False)])
def test_activo_cancela_con_la_cancelacion_comun_y_publica_solo_el_cambio_de_estado(estado, revierte):
    caso, repo, cancelacion, publicados, auditorias = _caso(estado=estado)
    resultado = _ejecutar(caso)
    assert cancelacion.llamadas == [(9, "Devolución manual: m", 3, revierte)]
    assert [n for n, _ in publicados] == ["pedido_estado_cambiado"]
    assert resultado["pedido_cancelado"] is True and resultado["pedido"]["estado"] == "CANCELADO"
    assert auditorias[0][6]["estado_pedido_previo"] == estado


def test_entregado_no_cancela_y_publica_pago_reembolsado_con_origen():
    caso, repo, cancelacion, publicados, _ = _caso(estado="ENTREGADO")
    resultado = _ejecutar(caso)
    assert cancelacion.llamadas == [] and resultado["pedido_cancelado"] is False
    assert [n for n, _ in publicados] == ["pago_reembolsado"] and publicados[0][1]["origen"] == "devolucion_manual"


def test_cancelado_acepta_cualquier_metodo_y_no_publica():
    caso, repo, cancelacion, publicados, _ = _caso(estado="CANCELADO", metodo="TARJETA")
    resultado = _ejecutar(caso)
    assert cancelacion.llamadas == [] and publicados == [] and resultado["pedido_cancelado"] is False


@pytest.mark.parametrize("kwargs,esperado", [
    ({"estado_pedido": "CANCELADO", "metodo": "TARJETA"}, True),
    ({"estado_pedido": "RECIBIDO", "metodo": "PAGOEFECTIVO"}, True),
    ({"estado_pedido": "ENTREGADO", "metodo": "PAGOEFECTIVO"}, True),
    ({"estado_pedido": "LISTO", "metodo": "YAPE"}, False),
    ({"estado_pedido": "RECIBIDO", "metodo": "PAGOEFECTIVO", "modalidad": "EN_MESA"}, False),
    ({"estado_pedido": "RECIBIDO", "metodo": "PAGOEFECTIVO", "estado_pago": "PENDIENTE"}, False),
    ({"estado_pedido": "RECIBIDO", "metodo": "PAGOEFECTIVO", "canal": "PRESENCIAL"}, False),
])
def test_devolucion_manual_disponible(kwargs, esperado):
    base = {"canal": "ONLINE", "estado_pago": "CONFIRMADO", "modalidad": "RECOJO"}
    assert devolucion_manual_disponible(**{**base, **kwargs}) is esperado
