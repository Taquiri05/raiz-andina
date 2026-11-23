"""Adaptador de Mercado Pago para reembolsos (HU-30): petición, idempotencia, timeout y convergencia. Sin red."""
import logging
from decimal import Decimal

import pytest
import requests

from app.modules.pagos.application.reembolso import ErrorPasarelaReembolso, RechazoPasarelaReembolso
from app.modules.pagos.infrastructure.reembolso_gateway import ReembolsoMercadoPago, parsear_timeout

TOKEN_SECRETO = "APP_USR-token-super-secreto-123"


class Respuesta:
    def __init__(self, estado, cuerpo=None):
        self.status_code, self._cuerpo = estado, cuerpo if cuerpo is not None else {}

    def json(self):
        return self._cuerpo


class HttpFalso:
    """Doble de `requests`: guarda las llamadas y responde lo que se le indique."""

    RequestException = requests.RequestException

    def __init__(self, post=None, get=None):
        self._post, self._get = post, get
        self.llamadas = []

    def post(self, url, **k):
        self.llamadas.append(("POST", url, k))
        if isinstance(self._post, Exception):
            raise self._post
        return self._post

    def get(self, url, **k):
        self.llamadas.append(("GET", url, k))
        if isinstance(self._get, Exception):
            raise self._get
        return self._get


def adaptador(http, timeout=(3.0, 10.0)):
    return ReembolsoMercadoPago(lambda: {"Authorization": f"Bearer {TOKEN_SECRETO}"}, timeout, http)


def test_arma_la_peticion_total_con_clave_de_idempotencia_y_timeout():
    http = HttpFalso(post=Respuesta(201, {"id": 2205, "amount": 38.5, "status": "approved"}))
    resultado = adaptador(http, (1.5, 7.0)).reembolsar_total("123456789", Decimal("38.50"), "clave-fija")
    metodo, url, k = http.llamadas[0]
    assert (metodo, url) == ("POST", "https://api.mercadopago.com/v1/payments/123456789/refunds")
    assert k["headers"]["X-Idempotency-Key"] == "clave-fija" and k["json"] == {} and k["timeout"] == (1.5, 7.0)
    assert resultado.reembolso_id == "2205" and resultado.monto == Decimal("38.5") and not resultado.ya_reembolsado


def test_la_repeticion_con_la_misma_clave_es_el_mismo_reembolso():
    http = HttpFalso(post=Respuesta(200, {"id": 2205, "amount": 38.5}))
    assert adaptador(http).reembolsar_total("1", Decimal("38.5"), "k").reembolso_id == "2205"


def test_no_registra_cabeceras_ni_tokens(caplog):
    caplog.set_level(logging.DEBUG)
    adaptador(HttpFalso(post=Respuesta(201, {"id": 1, "amount": 10}))).reembolsar_total("123456789", Decimal("10"), "k")
    with pytest.raises(ErrorPasarelaReembolso):
        adaptador(HttpFalso(post=Respuesta(503))).reembolsar_total("123456789", Decimal("10"), "k")
    with pytest.raises(ErrorPasarelaReembolso):
        adaptador(HttpFalso(post=requests.ConnectTimeout(f"fallo con {TOKEN_SECRETO}"))).reembolsar_total("123456789", Decimal("10"), "k")
    registro = "\n".join(r.getMessage() for r in caplog.records)
    assert TOKEN_SECRETO not in registro and "Bearer" not in registro and "123456789" not in registro
    assert "***6789" in registro  # los ids salen enmascarados


@pytest.mark.parametrize("fallo", [requests.ConnectTimeout("x"), requests.ReadTimeout("x"), requests.ConnectionError("x")])
def test_timeout_o_red_es_error_de_pasarela_reintentable(fallo):
    with pytest.raises(ErrorPasarelaReembolso):
        adaptador(HttpFalso(post=fallo)).reembolsar_total("1", Decimal("1"), "k")


@pytest.mark.parametrize("estado", [500, 502, 503, 401, 429])
def test_5xx_y_credenciales_son_error_de_pasarela(estado):
    with pytest.raises(ErrorPasarelaReembolso):
        adaptador(HttpFalso(post=Respuesta(estado))).reembolsar_total("1", Decimal("1"), "k")


def test_otro_4xx_es_un_rechazo_de_negocio():
    with pytest.raises(RechazoPasarelaReembolso):
        adaptador(HttpFalso(post=Respuesta(400, {"message": "monto inválido", "cause": [{"code": 3000}]}))).reembolsar_total(
            "1", Decimal("1"), "k"
        )


ESTADO_INVALIDO = {"message": "not valid for the current payment state", "cause": [{"code": 2063}]}


def test_2063_con_el_pago_refunded_converge_como_ya_reembolsado():
    consulta = Respuesta(200, {"status": "refunded", "transaction_amount_refunded": 38.5,
                              "refunds": [{"id": 2205, "amount": 38.5}]})
    http = HttpFalso(post=Respuesta(400, ESTADO_INVALIDO), get=consulta)
    resultado = adaptador(http).reembolsar_total("1", Decimal("38.5"), "k")
    assert resultado.ya_reembolsado and resultado.reembolso_id == "2205" and resultado.monto == Decimal("38.5")
    assert [m for m, *_ in http.llamadas] == ["POST", "GET"]


def test_2063_con_el_pago_en_otro_estado_NO_converge_es_rechazo():
    http = HttpFalso(post=Respuesta(400, ESTADO_INVALIDO), get=Respuesta(200, {"status": "approved"}))
    with pytest.raises(RechazoPasarelaReembolso):
        adaptador(http).reembolsar_total("1", Decimal("1"), "k")


@pytest.mark.parametrize("consulta", [requests.ReadTimeout("x"), Respuesta(500)])
def test_2063_si_no_se_puede_verificar_el_estado_es_error_de_pasarela(consulta):
    http = HttpFalso(post=Respuesta(400, ESTADO_INVALIDO), get=consulta)
    with pytest.raises(ErrorPasarelaReembolso):
        adaptador(http).reembolsar_total("1", Decimal("1"), "k")


@pytest.mark.parametrize(
    "texto, esperado", [("3,10", (3.0, 10.0)), ("1,2", (1.0, 2.0)), (None, (3.0, 10.0)), ("basura", (3.0, 10.0)), ("0,5", (3.0, 10.0))]
)
def test_parsear_timeout(texto, esperado):
    assert parsear_timeout(texto) == esperado
