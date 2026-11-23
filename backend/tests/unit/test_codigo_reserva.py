"""Código de confirmación de reservas: «RES-» + 4 caracteres sin ambiguos, único y con reintento ante colisión."""
import re
from types import SimpleNamespace

import pytest

from app.core.domain import codigos
from app.core.domain.codigos import ALFABETO_CODIGO, generar_codigo_reserva
from app.models.pedido import Pedido
from app.modules.reservas.application.service import ServicioReservas
from app.modules.reservas.domain.reglas import ErrorReglaReserva


def test_formato_res_mas_cuatro_caracteres_sin_ambiguos():
    for _ in range(300):
        codigo = generar_codigo_reserva()
        assert re.fullmatch(r"RES-[A-HJKMNP-Z2-9]{4}", codigo)
        assert not set("01OIL") & set(codigo[4:])


def test_usa_el_mismo_alfabeto_que_los_pedidos():
    from app.models import pedido

    assert pedido.ALFABETO_CODIGO is ALFABETO_CODIGO
    assert len(ALFABETO_CODIGO) == 31 and Pedido.generar_codigo().startswith("RAIZ-")


def test_colision_sortea_otro_codigo():
    ocupados = {"RES-AAAA"}
    sorteos = iter(["RES-AAAA", "RES-AAAA", "RES-BBBB"])
    repositorio = SimpleNamespace(existe_codigo=lambda c: c in ocupados)
    servicio = SimpleNamespace(_repositorio=repositorio)
    original = codigos.generar_codigo_reserva
    import app.modules.reservas.application.service as modulo

    modulo.generar_codigo_reserva = lambda: next(sorteos)
    try:
        assert ServicioReservas._generar_codigo_unico(servicio) == "RES-BBBB"
    finally:
        modulo.generar_codigo_reserva = original


def test_si_todo_colisiona_falla_con_error_claro():
    import app.modules.reservas.application.service as modulo

    original = modulo.generar_codigo_reserva
    modulo.generar_codigo_reserva = lambda: "RES-AAAA"
    try:
        servicio = SimpleNamespace(_repositorio=SimpleNamespace(existe_codigo=lambda c: True))
        with pytest.raises(ErrorReglaReserva) as error:
            ServicioReservas._generar_codigo_unico(servicio)
        assert error.value.status_code == 503
    finally:
        modulo.generar_codigo_reserva = original
