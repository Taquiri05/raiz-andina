"""Pruebas de las primitivas puras de Clean Architecture."""
from datetime import timedelta

import pytest

from app.core.domain import DomainEvent, InvariantViolation


def test_evento_de_dominio_copia_los_datos_y_usa_hora_de_lima():
    origen = {"pedido_id": 42}

    evento = DomainEvent("pedido.creado", origen)
    origen["pedido_id"] = 99

    assert evento.datos == {"pedido_id": 42}
    assert evento.ocurrido_en.utcoffset() == timedelta(hours=-5)

    with pytest.raises(TypeError):
        evento.datos["pedido_id"] = 100


def test_evento_de_dominio_exige_nombre():
    with pytest.raises(InvariantViolation):
        DomainEvent("   ")
