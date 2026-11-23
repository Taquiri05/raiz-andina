"""La aplicación de Pagos consume solo el puerto de Inventario."""
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.core.application import AfterCommitEvents
from app.modules.pagos.application.service import ErrorCasoUsoPago, PagosApplicationService


class Reloj:
    def now(self):
        return None


class Pasarela:
    def __init__(self):
        self.llamadas = 0

    def crear_pago(self, **_datos):
        self.llamadas += 1
        return {"id": "mp-1", "exitoso": None, "codigo_error": None}


class UowConInventario:
    def __init__(self):
        self.pedido = SimpleNamespace(id=1, codigo="RA-0001", total=Decimal("12.00"), usuario_id=None, invitado_email="x@raiz.pe")
        self.pedidos = SimpleNamespace(obtener=lambda _id: self.pedido)
        self.usuarios = SimpleNamespace(obtener=lambda _id: None)
        self.pagos = SimpleNamespace(crear_intento=lambda **datos: SimpleNamespace(id=1, estado="PENDIENTE", **datos), serializar=lambda pago: {"id": pago.id})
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
        servicio.crear_intento_pago(1, {"metodo": "TARJETA"})

    assert error.value.status_code == 409
    assert uow.rollback_llamado is True
    assert pasarela.llamadas == 0
