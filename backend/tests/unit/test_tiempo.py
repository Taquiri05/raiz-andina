"""Reloj de negocio America/Lima: independiente de la zona del servidor."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.core.domain.tiempo import a_columna, ahora_columna, ahora_lima, hoy_lima
from app.core.infrastructure.clock import SystemClock
from app.modules.pagos.application.confirmation import ConfirmarPagoVerificado


def test_lima_es_utc_menos_5_sin_horario_de_verano():
    for mes in (1, 7, 12):
        instante = datetime(2026, mes, 15, 12, 0, tzinfo=ZoneInfo("America/Lima"))
        assert instante.utcoffset() == timedelta(hours=-5)


def test_a_columna_convierte_un_instante_utc_a_hora_de_pared_de_lima():
    utc = datetime(2026, 11, 6, 20, 0, tzinfo=timezone.utc)
    assert a_columna(utc) == datetime(2026, 11, 6, 15, 0)
    assert a_columna(utc).tzinfo is None


def test_a_columna_respeta_un_valor_naive():
    ingenuo = datetime(2026, 11, 6, 9, 30)
    assert a_columna(ingenuo) == ingenuo


def test_a_columna_cruza_la_medianoche_de_lima():
    utc = datetime(2026, 11, 7, 3, 0, tzinfo=timezone.utc)
    assert a_columna(utc) == datetime(2026, 11, 6, 22, 0)


def test_system_clock_entrega_hora_de_lima_con_zona():
    ahora = SystemClock().now()
    assert ahora.utcoffset() == timedelta(hours=-5)
    assert abs(a_columna(ahora) - ahora_columna()) < timedelta(seconds=5)


def test_ahora_columna_y_hoy_son_coherentes_con_lima():
    referencia = datetime.now(ZoneInfo("America/Lima"))
    assert abs(ahora_lima() - referencia) < timedelta(seconds=5)
    assert hoy_lima() == ahora_columna().date()


class RelojUtc:
    """Reloj falso que entrega un instante UTC: simula un servidor en UTC."""

    def now(self):
        return datetime(2026, 11, 6, 20, 0, tzinfo=timezone.utc)


def test_pagado_at_se_guarda_con_la_misma_convencion_que_las_demas_columnas():
    class Pedido:
        estado_pago = "PENDIENTE"
        pagado_at = None
        id, codigo, sede_id, estado = 1, "RA-1", 1, "RECIBIDO"

    class Pago:
        id, estado, confirmado_at, codigo_error = 11, "PENDIENTE", None, None
        pedido = Pedido()

    class Pagos:
        def obtener_por_externo_para_actualizar(self, _):
            return Pago

    class Eventos:
        def add(self, _):
            pass

    class Uow:
        pagos = Pagos()
        events = Eventos()

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def commit(self):
            pass

        def rollback(self):
            pass

    ConfirmarPagoVerificado(lambda: Uow(), RelojUtc()).ejecutar("mp-11", {"exitoso": True})

    esperado = datetime(2026, 11, 6, 15, 0)  # 20:00 UTC = 15:00 en Lima
    assert Pago.confirmado_at == esperado
    assert Pago.pedido.pagado_at == esperado
