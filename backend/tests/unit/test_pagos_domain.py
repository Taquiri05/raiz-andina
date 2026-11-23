"""Reglas puras del dominio de Pagos."""
import pytest

from app.core.domain import InvariantViolation
from app.modules.pagos.domain import EstadoPago, evento_pago_confirmado


def test_evento_pago_confirmado_conserva_el_payload_del_bus_existente():
    evento = evento_pago_confirmado(
        pago_id=4,
        pedido_id=9,
        codigo="RA-0009",
        sede_id=2,
        estado="RECIBIDO",
        estado_pago="CONFIRMADO",
    )

    assert evento.nombre == "pago_confirmado"
    assert dict(evento.datos) == {
        "pago_id": 4,
        "pedido_id": 9,
        "codigo": "RA-0009",
        "sede_id": 2,
        "estado": "RECIBIDO",
        "estado_pago": "CONFIRMADO",
    }


def test_evento_pago_confirmado_rechaza_un_estado_no_confirmado():
    with pytest.raises(InvariantViolation):
        evento_pago_confirmado(
            pago_id=4,
            pedido_id=9,
            codigo="RA-0009",
            sede_id=2,
            estado="RECIBIDO",
            estado_pago=EstadoPago.PENDIENTE,
        )
