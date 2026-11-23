"""Reglas puras de HU-39: hora de fin, tolerancia y estados de llegada."""
from datetime import date, datetime, time

from app.modules.reservas.domain.reglas import (
    ESTADOS_ACTIVOS,
    hora_fin,
    parametro_minutos,
    puede_transicionar,
    se_solapan,
    sin_llegada_vencida,
)

HOY = date(2026, 11, 6)


def _reserva(estado="confirmada", hora=time(13, 0)):
    return {"estado": estado, "fecha": HOY, "hora": hora}


def test_hora_fin_suma_la_duracion_configurada():
    assert hora_fin(HOY, time(13, 0), 90) == datetime(2026, 11, 6, 14, 30)


def test_no_show_solo_despues_de_la_tolerancia():
    assert not sin_llegada_vencida(_reserva(), datetime(2026, 11, 6, 13, 15), 15)
    assert sin_llegada_vencida(_reserva(), datetime(2026, 11, 6, 13, 16), 15)
    assert sin_llegada_vencida(_reserva("pendiente"), datetime(2026, 11, 6, 14, 0), 15)


def test_una_reserva_que_ya_llego_nunca_es_no_show():
    for estado in ("asistio", "completada", "cancelada"):
        assert not sin_llegada_vencida(_reserva(estado), datetime(2026, 11, 6, 23, 0), 15)


def test_asistio_solo_desde_confirmada_y_termina_en_completada():
    assert puede_transicionar("confirmada", "asistio")
    assert not puede_transicionar("pendiente", "asistio")
    assert puede_transicionar("asistio", "completada")
    assert not puede_transicionar("asistio", "cancelada")


def test_una_reserva_asistio_sigue_bloqueando_la_mesa():
    assert "asistio" in ESTADOS_ACTIVOS
    existente = {"estado": "asistio", "fecha": HOY, "hora": time(13, 0)}
    assert se_solapan(HOY, time(14, 0), 2, existente)


def test_parametro_minutos_invalido_usa_el_defecto():
    assert parametro_minutos("20", 15) == 20
    for malo in (None, "", "x", "0", "-4"):
        assert parametro_minutos(malo, 15) == 15
