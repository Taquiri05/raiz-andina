"""Reglas puras de la lista de espera (HU-38): solapamiento de franjas, invariante, FIFO y token."""
from datetime import date, datetime, time, timedelta

import pytest

from app.modules.lista_espera.domain import reglas as r
from app.modules.reservas.domain.reglas import se_solapan as se_solapan_reservas

DIA = date(2026, 12, 1)
BLOQUEO = 120  # bloqueo_reserva_horas = 2


def _entrada(id_, hora, creada=None, estado="ESPERANDO", notificado_at=None, fecha=DIA):
    return {
        "id": id_, "fecha": fecha, "hora": hora, "estado": estado, "notificado_at": notificado_at,
        "created_at": creada or datetime(2026, 11, 1, 10, 0, 0),
    }


def test_la_franja_dura_lo_que_bloquea_una_reserva_no_la_duracion_de_atencion():
    inicio, fin = r.franja(DIA, time(13, 0), BLOQUEO)
    assert fin - inicio == timedelta(hours=2)


@pytest.mark.parametrize(
    "hora_a, hora_b, esperado",
    [
        (time(13, 0), time(13, 0), True),    # misma franja
        (time(13, 0), time(13, 30), True),   # solapadas parcialmente
        (time(13, 0), time(14, 59), True),   # empieza dentro de la franja
        (time(13, 0), time(15, 0), False),   # contiguas: la una empieza cuando termina la otra
        (time(13, 0), time(20, 0), False),   # distintas
        (time(20, 0), time(18, 30), True),   # solapa por la izquierda
    ],
)
def test_solapamiento_de_franjas(hora_a, hora_b, esperado):
    assert r.franjas_se_solapan(DIA, hora_a, DIA, hora_b, BLOQUEO) is esperado


def test_otro_dia_nunca_solapa():
    assert not r.franjas_se_solapan(DIA, time(13, 0), DIA + timedelta(days=1), time(13, 0), BLOQUEO)


def test_equivale_al_solapamiento_de_reservas_en_toda_la_cuadricula():
    """El dominio no puede importar el de Reservas: este test garantiza que dicen lo mismo."""
    horas = [time(h, m) for h in range(10, 23) for m in (0, 30)]
    for a in horas:
        for b in horas:
            reserva = {"estado": "pendiente", "fecha": DIA, "hora": b}
            assert r.franjas_se_solapan(DIA, a, DIA, b, BLOQUEO) == se_solapan_reservas(DIA, a, 2, reserva)


def test_notificacion_vigente_y_vencida():
    ahora = datetime(2026, 12, 1, 12, 0)
    assert r.notificacion_vigente(ahora - timedelta(minutes=14), ahora, 15)
    assert not r.notificacion_vigente(ahora - timedelta(minutes=15), ahora, 15)
    assert not r.notificacion_vigente(None, ahora, 15)


def test_fifo_desempata_por_id():
    mismo_instante = datetime(2026, 11, 1, 10, 0, 0)
    entradas = [_entrada(7, time(13, 0), creada=mismo_instante), _entrada(3, time(13, 0), creada=mismo_instante),
                _entrada(5, time(13, 0), creada=mismo_instante - timedelta(seconds=1))]
    assert [e["id"] for e in r.ordenar_fifo(entradas)] == [5, 3, 7]


def test_invariante_necesita_mas_mesas_libres_que_avisos_vigentes():
    assert r.puede_notificar(1, 0)
    assert not r.puede_notificar(1, 1)
    assert r.puede_notificar(2, 1)
    assert not r.puede_notificar(0, 0)


def test_una_notificada_a_las_13_no_bloquea_a_otra_de_las_20_pero_si_a_la_de_las_13_30():
    ahora = datetime(2026, 12, 1, 9, 0)
    notificada = _entrada(1, time(13, 0), estado="NOTIFICADO", notificado_at=ahora - timedelta(minutes=1))
    a_las_20 = _entrada(2, time(20, 0))
    a_las_13_30 = _entrada(3, time(13, 30))
    assert r.contar_vigentes_solapadas(a_las_20, [notificada], ahora, 15, BLOQUEO) == 0
    assert r.contar_vigentes_solapadas(a_las_13_30, [notificada], ahora, 15, BLOQUEO) == 1


def test_una_notificada_vencida_no_cuenta():
    ahora = datetime(2026, 12, 1, 9, 0)
    vencida = _entrada(1, time(13, 0), estado="NOTIFICADO", notificado_at=ahora - timedelta(minutes=30))
    assert r.contar_vigentes_solapadas(_entrada(2, time(13, 0)), [vencida], ahora, 15, BLOQUEO) == 0


def test_una_entrada_no_se_cuenta_a_si_misma():
    ahora = datetime(2026, 12, 1, 9, 0)
    propia = _entrada(1, time(13, 0), estado="NOTIFICADO", notificado_at=ahora)
    assert r.contar_vigentes_solapadas(propia, [propia], ahora, 15, BLOQUEO) == 0


def test_posicion_solo_entre_las_esperando_de_franja_solapada():
    t0 = datetime(2026, 11, 1, 10, 0, 0)
    esperando = [
        _entrada(1, time(13, 0), creada=t0),
        _entrada(2, time(20, 0), creada=t0 + timedelta(seconds=1)),   # otra franja: no cuenta
        _entrada(3, time(13, 30), creada=t0 + timedelta(seconds=2)),
    ]
    assert r.posicion_en_cola(esperando[0], esperando, BLOQUEO) == 1
    assert r.posicion_en_cola(esperando[2], esperando, BLOQUEO) == 2
    assert r.posicion_en_cola(esperando[1], esperando, BLOQUEO) == 1
    assert r.posicion_en_cola(_entrada(9, time(13, 0), estado="NOTIFICADO"), esperando, BLOQUEO) is None


def test_anticipacion_vencida():
    ahora = datetime(2026, 12, 1, 12, 0)
    assert r.anticipacion_vencida(DIA, time(12, 59), ahora, 60)
    assert not r.anticipacion_vencida(DIA, time(13, 0), ahora, 60)


def test_contacto_normalizado_para_la_identidad_del_invitado():
    assert r.normalizar_contacto("987 654-321") == "987654321"
    assert r.normalizar_contacto("+51 (987) 654.321") == "+51987654321"


def test_token_solo_valida_con_su_hash():
    token = r.generar_token()
    assert len(r.hash_token(token)) == 64 and r.hash_token(token) != token
    assert r.token_valido(token, r.hash_token(token))
    assert not r.token_valido("otro", r.hash_token(token))
    assert not r.token_valido(None, r.hash_token(token))
    assert not r.token_valido(token, None)


def test_los_errores_llevan_estado_y_codigo():
    assert (r.hay_disponibilidad().status_code, r.hay_disponibilidad().codigo) == (409, "HAY_DISPONIBILIDAD")
    assert (r.sin_mesa_adecuada().status_code, r.sin_mesa_adecuada().codigo) == (422, "SIN_MESA_ADECUADA")
    assert (r.sede_inactiva().status_code, r.sede_inactiva().codigo) == (409, "SEDE_INACTIVA")
    assert r.duplicada().codigo == "LISTA_ESPERA_DUPLICADA"
    assert r.limite_alcanzado(3).codigo == "LIMITE_LISTA_ESPERA"
