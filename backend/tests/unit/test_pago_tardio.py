"""Pago tardío (V18): procesamiento, job de reintento, anulación en origen y su adaptador. Sin Flask ni base de datos."""
import logging
from datetime import datetime
from decimal import Decimal

import pytest
import requests

from app.modules.pagos.application.anulacion import (
    ANULADO,
    NO_ANULABLE,
    AnularPagosPendientes,
    ErrorPasarelaAnulacion,
)
from app.modules.pagos.application.pago_tardio import ProcesarPagoTardio, ReintentarReembolsosTardios
from app.modules.pagos.domain.reembolso import (
    ErrorReembolso,
    error_pasarela,
    metodo_no_reembolsable,
    reembolso_rechazado,
    ya_reembolsado,
)
from app.modules.pagos.infrastructure.reembolso_gateway import (
    AnulacionMercadoPago,
    AnulacionSimulada,
    SelectorAnulacionPasarela,
)


class Reloj:
    def now(self):
        return datetime(2026, 11, 9, 8, 0, 0)


def datos(**cambios):
    base = {"id": 1, "estado": "CONFIRMADO", "canal": "ONLINE", "metodo": "TARJETA", "monto": Decimal("10.00"),
            "mp_payment_id": "123456789", "pedido_id": 7, "codigo": "RA-TEST007", "sede_id": 1, "pedido_estado": "CANCELADO",
            "reembolso_intentos": 0, "por_devolver_alertado_at": None}
    base.update(cambios)
    return base


class Repo:
    def __init__(self, pago=None, candidatos=None):
        self.pago = pago if pago is not None else datos()
        self.intentos = self.pago["reembolso_intentos"]
        self.alertado = False
        self.alertas_pedidas = 0
        self._candidatos = candidatos or []
        self.args_candidatos = None

    def datos_pago(self, pago_id):
        return self.pago

    def incrementar_intentos(self, pago_id):
        self.intentos += 1
        return self.intentos

    def marcar_alerta_por_devolver(self, pago_id, instante):
        self.alertas_pedidas += 1
        if self.alertado:
            return False
        self.alertado = True
        return True

    def candidatos_reintento(self, max_intentos, confirmado_antes_de, limite):
        self.args_candidatos = (max_intentos, confirmado_antes_de, limite)
        return self._candidatos


class Reembolsos:
    def __init__(self, error=None):
        self.error = error
        self.llamadas = []

    def reembolsar(self, pago_id, **k):
        self.llamadas.append((pago_id, k))
        if self.error:
            raise self.error
        return {"pago": {"estado": "REEMBOLSADO"}}


def armar(pago=None, error=None, max_intentos=3):
    repo, reembolsos, eventos = Repo(pago), Reembolsos(error), []
    procesar = ProcesarPagoTardio(repo, reembolsos, Reloj(), lambda n, d: eventos.append((n, d)), max_intentos)
    return procesar, repo, reembolsos, eventos


def test_reembolsa_con_origen_pago_tardio_sin_usuario():
    procesar, _, reembolsos, eventos = armar()
    assert procesar.ejecutar(1) == "reembolsado"
    assert reembolsos.llamadas == [(1, {"origen": "pago_tardio"})] and eventos == []


@pytest.mark.parametrize(
    "pago",
    [datos(estado="REEMBOLSADO"), datos(estado="PENDIENTE"), datos(canal="PRESENCIAL"), datos(pedido_estado="RECIBIDO")],
)
def test_omite_lo_que_no_es_un_pago_tardio(pago):
    procesar, _, reembolsos, eventos = armar(pago)
    assert procesar.ejecutar(1) == "omitido" and reembolsos.llamadas == [] and eventos == []


def test_si_otro_camino_ya_lo_resolvio_se_omite_sin_alertar():
    procesar, repo, _, eventos = armar(error=ya_reembolsado())
    assert procesar.ejecutar(1) == "omitido" and eventos == [] and repo.alertas_pedidas == 0


def test_fallo_de_la_pasarela_se_reintenta_hasta_el_tope_y_luego_alerta_una_sola_vez():
    procesar, repo, _, eventos = armar(error=error_pasarela("timeout"), max_intentos=3)
    assert [procesar.ejecutar(1) for _ in range(2)] == ["reintentar", "reintentar"]
    assert eventos == [] and repo.intentos == 2
    assert procesar.ejecutar(1) == "por_devolver"  # 3.er intento: se agota
    assert [n for n, _ in eventos] == ["pago_por_devolver"]
    assert "3 intentos" in eventos[0][1]["motivo"]
    procesar.ejecutar(1)  # ya alertado: el UPDATE condicional no gana, no se repite el aviso
    assert [n for n, _ in eventos] == ["pago_por_devolver"]


def test_pagoefectivo_queda_por_devolver_con_una_alerta_y_sin_llamar_a_la_pasarela():
    procesar, _, reembolsos, eventos = armar(datos(metodo="PAGOEFECTIVO"))
    assert procesar.ejecutar(1) == "por_devolver" and procesar.ejecutar(1) == "por_devolver"
    assert reembolsos.llamadas == [] and [n for n, _ in eventos] == ["pago_por_devolver"]
    assert eventos[0][1]["metodo"] == "PAGOEFECTIVO" and eventos[0][1]["sede_id"] == 1


@pytest.mark.parametrize("error", [reembolso_rechazado("no admite"), metodo_no_reembolsable()])
def test_un_rechazo_no_se_reintenta_va_directo_a_por_devolver(error):
    procesar, repo, _, eventos = armar(error=error)
    assert procesar.ejecutar(1) == "por_devolver" and repo.intentos == 0
    assert [n for n, _ in eventos] == ["pago_por_devolver"]


def test_el_job_toma_candidatos_con_holgura_y_limite_y_resume():
    repo = Repo(candidatos=[1, 2, 3])
    reembolsos = Reembolsos()
    procesar = ProcesarPagoTardio(repo, reembolsos, Reloj(), lambda *a: None, 3)
    resumen = ReintentarReembolsosTardios(repo, procesar, Reloj(), 3, limite_por_ciclo=20, holgura_segundos=60).ejecutar()
    assert repo.args_candidatos == (3, datetime(2026, 11, 9, 7, 59, 0), 20)
    assert resumen == {"evaluados": 3, "reembolsados": 3, "reintentar": 0, "por_devolver": 0, "omitidos": 0}
    assert [c[0] for c in reembolsos.llamadas] == [1, 2, 3]


# ------------------------------------------------------------------------------------ anulación en origen
class RepoPendientes:
    def __init__(self, pagos=None, error=None):
        self.pagos, self.error = pagos if pagos is not None else [{"id": 1, "mp_payment_id": "987654321"}], error

    def pagos_pendientes_de_pedido(self, pedido_id):
        if self.error:
            raise self.error
        return self.pagos


class PasarelaAnular:
    def __init__(self, resultado=ANULADO, error=None):
        self.resultado, self.error, self.llamadas = resultado, error, []

    def anular(self, mp_payment_id):
        self.llamadas.append(mp_payment_id)
        if self.error:
            raise self.error
        return self.resultado


class SelectorUnico:
    def __init__(self, pasarela):
        self.pasarela = pasarela

    def para(self, mp_payment_id):
        return self.pasarela


def test_anula_el_pago_pendiente():
    pasarela = PasarelaAnular()
    assert AnularPagosPendientes(RepoPendientes(), SelectorUnico(pasarela)).ejecutar(7) == [ANULADO]
    assert pasarela.llamadas == ["987654321"]


def test_un_2018_no_es_error_se_registra_y_la_ruta_tardia_lo_recoge(caplog):
    caplog.set_level(logging.INFO)
    resultado = AnularPagosPendientes(RepoPendientes(), SelectorUnico(PasarelaAnular(NO_ANULABLE))).ejecutar(7)
    assert resultado == [NO_ANULABLE]
    assert "ruta tardía" in caplog.text and "987654321" not in caplog.text and "***4321" in caplog.text


@pytest.mark.parametrize("error", [ErrorPasarelaAnulacion("timeout"), RuntimeError("inesperado")])
def test_un_fallo_best_effort_nunca_propaga(error):
    assert AnularPagosPendientes(RepoPendientes(), SelectorUnico(PasarelaAnular(error=error))).ejecutar(7) == ["error"]


def test_si_ni_siquiera_se_pueden_listar_los_pagos_tampoco_propaga():
    assert AnularPagosPendientes(RepoPendientes(error=RuntimeError("bd")), SelectorUnico(PasarelaAnular())).ejecutar(7) == []


def test_sin_pasarela_aplicable_se_omite():
    assert AnularPagosPendientes(RepoPendientes(), SelectorUnico(None)).ejecutar(7) == ["omitido"]


# ---------------------------------------------------------------- adaptador de Mercado Pago para anular
TOKEN = "APP_USR-token-secreto-777"


class Respuesta:
    def __init__(self, estado, cuerpo=None):
        self.status_code, self._cuerpo = estado, cuerpo if cuerpo is not None else {}

    def json(self):
        return self._cuerpo


class Http:
    RequestException = requests.RequestException

    def __init__(self, respuesta):
        self.respuesta, self.llamadas = respuesta, []

    def put(self, url, **k):
        self.llamadas.append((url, k))
        if isinstance(self.respuesta, Exception):
            raise self.respuesta
        return self.respuesta


def adaptador(http):
    return AnulacionMercadoPago(lambda: {"Authorization": f"Bearer {TOKEN}"}, (1.5, 7.0), http)


def test_anula_con_put_cancelled_y_timeout_corto():
    http = Http(Respuesta(200, {"status": "cancelled"}))
    assert adaptador(http).anular("987654321") == ANULADO
    url, k = http.llamadas[0]
    assert url == "https://api.mercadopago.com/v1/payments/987654321"
    assert k["json"] == {"status": "cancelled"} and k["timeout"] == (1.5, 7.0)


def test_400_con_codigo_2018_es_no_anulable_y_otro_400_es_error():
    ya = Http(Respuesta(400, {"cause": [{"code": 2018}]}))
    assert adaptador(ya).anular("1") == NO_ANULABLE
    with pytest.raises(ErrorPasarelaAnulacion):
        adaptador(Http(Respuesta(400, {"cause": [{"code": 2016}]}))).anular("1")


@pytest.mark.parametrize("respuesta", [Respuesta(500), Respuesta(404), requests.ReadTimeout("x"), requests.ConnectionError("x")])
def test_fallos_tecnicos_son_error_de_pasarela(respuesta):
    with pytest.raises(ErrorPasarelaAnulacion):
        adaptador(Http(respuesta)).anular("1")


def test_la_anulacion_no_registra_cabeceras_ni_tokens(caplog):
    caplog.set_level(logging.DEBUG)
    adaptador(Http(Respuesta(200))).anular("987654321")
    with pytest.raises(ErrorPasarelaAnulacion):
        adaptador(Http(requests.ConnectTimeout(f"fallo {TOKEN}"))).anular("987654321")
    assert TOKEN not in caplog.text and "Bearer" not in caplog.text and "987654321" not in caplog.text


def test_selector_de_anulacion_dev_en_produccion_no_llama_a_nada():
    mp, simulado = PasarelaAnular(), AnulacionSimulada()
    assert SelectorAnulacionPasarela(lambda: "production", mp, simulado).para("dev-abc") is None
    assert SelectorAnulacionPasarela(lambda: "development", mp, simulado).para("dev-abc") is simulado
    assert SelectorAnulacionPasarela(lambda: "production", mp, simulado).para("123456") is mp
