"""Formato de 12 horas en hora de Lima (solo presentación): 9:05 p. m., 12:00 a. m., etc."""
from datetime import datetime, time, timezone

import pytest

from app.core.domain.tiempo import formatear_fecha_hora_12h, formatear_hora_12h


@pytest.mark.parametrize(
    "hora, esperado",
    [
        (time(0, 0), "12:00 a. m."),
        (time(0, 30), "12:30 a. m."),
        (time(1, 5), "1:05 a. m."),
        (time(11, 59), "11:59 a. m."),
        (time(12, 0), "12:00 p. m."),
        (time(12, 30), "12:30 p. m."),
        (time(13, 5), "1:05 p. m."),
        (time(21, 5), "9:05 p. m."),
        (time(23, 59), "11:59 p. m."),
    ],
)
def test_hora_en_12_horas(hora, esperado):
    assert formatear_hora_12h(hora) == esperado


def test_con_segundos():
    assert formatear_hora_12h(time(21, 5, 7), con_segundos=True) == "9:05:07 p. m."


def test_fecha_con_hora():
    assert formatear_fecha_hora_12h(datetime(2026, 11, 9, 21, 5)) == "09/11/2026, 9:05 p. m."
    assert formatear_fecha_hora_12h(datetime(2026, 11, 9, 0, 0, 0)) == "09/11/2026, 12:00 a. m."


def test_un_instante_utc_se_muestra_en_hora_de_lima():
    # 02:05 UTC del 10/11 son las 21:05 del 09/11 en Lima (UTC-5, sin horario de verano).
    instante = datetime(2026, 11, 10, 2, 5, tzinfo=timezone.utc)
    assert formatear_hora_12h(instante) == "9:05 p. m."
    assert formatear_fecha_hora_12h(instante) == "09/11/2026, 9:05 p. m."


def test_un_datetime_sin_zona_se_toma_como_hora_de_lima():
    assert formatear_hora_12h(datetime(2026, 11, 9, 21, 5)) == "9:05 p. m."
