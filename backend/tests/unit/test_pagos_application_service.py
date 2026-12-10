"""Pruebas de seguridad de los casos de uso operativos de Pagos."""
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.core.application import AfterCommitEvents
from app.modules.pagos.application.service import EMAIL_POR_DEFECTO, PagosApplicationService


class RelojFijo:
    def now(self):
        return datetime(2026, 11, 4, 15, 0, 0)


class PasarelaEspia:
    def __init__(self):
        self.datos_creacion = []

    def crear_pago(self, **datos):
        self.datos_creacion.append(datos)
        return {"id": "mp-servidor", "exitoso": None, "codigo_error": None}


class RepositorioPedidosFalso:
    def __init__(self, pedido):
        self.pedido = pedido

    def obtener_para_cobro(self, _pedido_id):
        return self.pedido

    def plazo_pago_minutos(self):
        return 30


class RepositorioUsuariosFalso:
    def obtener(self, _usuario_id):
        return None


class RepositorioPagosFalso:
    def __init__(self):
        self.creados = []

    def crear_intento(self, **datos):
        pago = SimpleNamespace(id=4, estado="PENDIENTE", pedido=self.pedido, **datos)
        self.creados.append(pago)
        return pago

    def pendiente_del_pedido(self, _pedido_id):
        return None

    def obtener_por_id_para_actualizar(self, _pago_id):
        return self.creados[0]

    def serializar(self, pago):
        return {
            "id": pago.id,
            "pedido_id": pago.pedido_id,
            "monto": float(pago.monto),
            "estado": pago.estado,
        }


class UowFalsa:
    def __init__(self, pedido):
        self.pedidos = RepositorioPedidosFalso(pedido)
        self.usuarios = RepositorioUsuariosFalso()
        self.pagos = RepositorioPagosFalso()
        self.webhooks = SimpleNamespace()
        self.events = AfterCommitEvents()
        self.commits = 0

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if exc_type is not None:
            self.rollback()
        return False

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.events.discard()


@pytest.mark.parametrize(("rol", "correo_destinatario", "esperado"), [
    ("MOZO", None, EMAIL_POR_DEFECTO),
    ("MOZO", "destinatario@example.test", "destinatario@example.test"),
    ("CLIENTE", None, "titular@example.test"),
])
def test_correo_para_pasarela_separa_titular_y_destinatario(monkeypatch, rol, correo_destinatario, esperado):
    pedido = SimpleNamespace(usuario_id=1, invitado_email=correo_destinatario)
    uow = UowFalsa(pedido)
    monkeypatch.setattr(uow.usuarios, "obtener", lambda _: SimpleNamespace(rol=rol, email="titular@example.test"))
    servicio = PagosApplicationService(
        uow_factory=lambda: uow, gateway_provider=PasarelaEspia, clock=RelojFijo(), max_intentos_conciliacion=5,
    )
    assert servicio._email_cliente(uow, pedido) == esperado


def test_crear_intento_ignora_monto_y_correo_enviados_por_el_cliente():
    pedido = SimpleNamespace(
        id=12,
        codigo="RA-0012",
        sede_id=1,
        total=Decimal("38.50"),
        usuario_id=None,
        validar_token_seguimiento=lambda token: token == "autorizado",
        modalidad="RECOJO", estado="RECIBIDO", estado_pago="PENDIENTE",
        created_at=datetime(2026, 11, 4, 15, 0, 0),
        invitado_email="dueña@raizandina.pe",
    )
    uow = UowFalsa(pedido)
    uow.pagos.pedido = pedido
    pasarela = PasarelaEspia()
    servicio = PagosApplicationService(
        uow_factory=lambda: uow,
        gateway_provider=lambda: pasarela,
        clock=RelojFijo(),
        max_intentos_conciliacion=5,
    )

    resultado = servicio.crear_intento_pago(
        pedido.id,
        {
            "metodo": "TARJETA",
            "monto": "0.01",
            "email": "atacante@ejemplo.com",
            "token_pago": {"token": "simulado", "payment_method_id": "visa", "installments": 1,
                           "transaction_amount": "0.01"},
        },
        token_seguimiento="autorizado",
    )

    assert pasarela.datos_creacion[0]["monto"] == Decimal("38.50")
    assert pasarela.datos_creacion[0]["email"] == "dueña@raizandina.pe"
    assert uow.pagos.creados[0].monto == Decimal("38.50")
    assert resultado["monto"] == 38.5
