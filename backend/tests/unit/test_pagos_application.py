"""Casos de uso de Pagos aislados de Flask y SQLAlchemy."""
from datetime import datetime
from types import SimpleNamespace

from app.core.application import AfterCommitEvents
from app.modules.pagos.application import ConfirmarPagoVerificado


class RelojFijo:
    def now(self):
        return datetime(2026, 11, 4, 12, 0, 0)


class RepositorioFalso:
    def __init__(self, pago):
        self.pago = pago
        self.ids_bloqueados = []

    def obtener_por_externo_para_actualizar(self, payment_id):
        self.ids_bloqueados.append(payment_id)
        return self.pago


class UowFalsa:
    def __init__(self, pago):
        self.pagos = RepositorioFalso(pago)
        self.events = AfterCommitEvents()
        self.commits = 0
        self.rollbacks = 0
        self.eventos_publicados = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if exc_type is not None:
            self.rollback()
        return False

    def commit(self):
        self.commits += 1
        self.eventos_publicados.extend(self.events.drain())

    def rollback(self):
        self.rollbacks += 1
        self.events.discard()


def _pago_pendiente():
    pedido = SimpleNamespace(
        id=7,
        codigo="RA-0007",
        sede_id=3,
        estado="RECIBIDO",
        estado_pago="PENDIENTE",
        pagado_at=None,
    )
    return SimpleNamespace(
        id=11,
        estado="PENDIENTE",
        confirmado_at=None,
        codigo_error=None,
        pedido=pedido,
    )


def test_confirmacion_actualiza_pago_y_pedido_en_un_commit_y_publica_despues():
    pago = _pago_pendiente()
    uow = UowFalsa(pago)
    caso_uso = ConfirmarPagoVerificado(lambda: uow, RelojFijo())

    resultado = caso_uso.ejecutar("mp-11", {"exitoso": True})

    assert resultado == {"encontrado": True, "pago_id": 11, "estado": "CONFIRMADO"}
    assert uow.pagos.ids_bloqueados == ["mp-11"]
    assert uow.commits == 1
    assert pago.confirmado_at == datetime(2026, 11, 4, 12, 0, 0)
    assert pago.pedido.estado_pago == "CONFIRMADO"
    assert [evento.nombre for evento in uow.eventos_publicados] == ["pago_confirmado"]


def test_confirmacion_repetida_es_idempotente_y_no_publica_otro_evento():
    pago = _pago_pendiente()
    pago.estado = "CONFIRMADO"
    uow = UowFalsa(pago)

    resultado = ConfirmarPagoVerificado(lambda: uow, RelojFijo()).ejecutar(
        "mp-11", {"exitoso": True}
    )

    assert resultado["idempotente"] is True
    assert uow.commits == 1
    assert uow.eventos_publicados == []
