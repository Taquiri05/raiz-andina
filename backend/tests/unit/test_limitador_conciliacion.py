"""Límite de frecuencia de la conciliación bajo demanda (máx. 1 consulta cada 5 s por pedido)."""
import fakeredis

from app.modules.pagos.infrastructure import limitador as modulo
from app.modules.pagos.infrastructure.limitador import LimitadorFrecuenciaRedis


def test_solo_la_primera_operacion_de_la_ventana_tiene_permiso():
    limitador = LimitadorFrecuenciaRedis(fakeredis.FakeRedis(decode_responses=True))
    assert limitador.permitir("pagos:conciliacion:A", 5) is True
    assert limitador.permitir("pagos:conciliacion:A", 5) is False
    assert limitador.permitir("pagos:conciliacion:B", 5) is True


def test_redis_caido_degrada_a_limite_local_sin_dejar_pasar_rafagas():
    class RedisCaido:
        def set(self, *args, **kwargs):
            raise ConnectionError("sin redis")

    modulo._USOS_LOCALES.clear()
    limitador = LimitadorFrecuenciaRedis(RedisCaido())
    assert limitador.permitir("pagos:conciliacion:X", 5) is True
    assert limitador.permitir("pagos:conciliacion:X", 5) is False
    modulo._USOS_LOCALES.clear()
