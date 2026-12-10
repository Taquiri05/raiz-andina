"""La aplicación de Pagos consume solo el puerto de Inventario."""
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.core.application import AfterCommitEvents
from app.modules.pagos.application.service import ErrorCasoUsoPago, PagosApplicationService


class Reloj:
    instante = datetime(2026, 12, 2, 12)

    def now(self):
        return self.instante


class Pasarela:
    def __init__(self):
        self.llamadas = 0

    def crear_pago(self, **_datos):
        self.llamadas += 1
        return {"id": "mp-1", "exitoso": None, "codigo_error": None}


class UowConInventario:
    def __init__(self):
        self.pedido = SimpleNamespace(
            id=1, codigo="RA-0001", total=Decimal("12.00"), usuario_id=1,
            modalidad="RECOJO", estado="RECIBIDO", estado_pago="PENDIENTE", created_at=Reloj.instante,
        )
        self.pedidos = SimpleNamespace(obtener_para_cobro=lambda _id: self.pedido, plazo_pago_minutos=lambda: 15)
        self.pagos = SimpleNamespace(pendiente_del_pedido=lambda _id: None)
        self.inventario = SimpleNamespace(verificar_disponibilidad_pedido=lambda _pedido: {"disponible": False})
        self.events = AfterCommitEvents()
        self.rollback_llamado = False

    def __enter__(self): return self
    def __exit__(self, *_args): return False
    def commit(self): pass
    def rollback(self): self.rollback_llamado = True


def test_pago_no_llama_a_pasarela_si_el_puerto_informa_sin_stock():
    uow = UowConInventario()
    pasarela = Pasarela()
    servicio = PagosApplicationService(lambda: uow, lambda: pasarela, Reloj(), 5)

    with pytest.raises(ErrorCasoUsoPago) as error:
        servicio.crear_intento_pago(
            1, {"metodo": "TARJETA",
                "token_pago": {"token": "simulado", "payment_method_id": "visa", "installments": 1}},
            usuario_id=1,
        )

    assert error.value.status_code == 409
    assert error.value.codigo == "STOCK_INSUFICIENTE"
    assert uow.rollback_llamado is True
    assert pasarela.llamadas == 0
