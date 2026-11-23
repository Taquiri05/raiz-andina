"""Adaptadores del puerto PasarelaReembolso: Mercado Pago real y simulado, y el selector entre ambos.

SEGURIDAD: nunca se registran cabeceras, tokens ni cuerpos completos; solo códigos HTTP e ids enmascarados.
"""
import logging
import secrets
from decimal import Decimal
from typing import Any, Callable

import requests

from app.modules.pagos.application.reembolso import (
    ErrorPasarelaReembolso,
    PasarelaReembolso,
    RechazoPasarelaReembolso,
    ResultadoPasarela,
)
from app.modules.pagos.domain.reembolso import enmascarar, usa_pasarela_simulada

logger = logging.getLogger(__name__)
BASE_URL = "https://api.mercadopago.com"
CODIGO_ESTADO_INVALIDO = 2063  # «The action requested is not valid for the current payment state»


def parsear_timeout(texto: str | None) -> tuple[float, float]:
    """«conexión,lectura» en segundos; por defecto 3 y 10."""
    try:
        conexion, lectura = (float(x) for x in str(texto or "3,10").split(","))
        if conexion > 0 and lectura > 0:
            return conexion, lectura
    except (ValueError, TypeError):
        pass
    return 3.0, 10.0


class ReembolsoMercadoPago:
    """POST /v1/payments/{id}/refunds (total, cuerpo vacío) con X-Idempotency-Key derivada del pago."""

    def __init__(
        self,
        cabeceras: Callable[[], dict[str, str]],
        timeout: tuple[float, float],
        http: Any = requests,
    ) -> None:
        self._cabeceras = cabeceras
        self._timeout = timeout
        self._http = http

    def reembolsar_total(self, mp_payment_id: str, monto: Decimal, clave_idempotencia: str) -> ResultadoPasarela:
        try:
            respuesta = self._http.post(
                f"{BASE_URL}/v1/payments/{mp_payment_id}/refunds",
                headers={**self._cabeceras(), "X-Idempotency-Key": clave_idempotencia},
                json={},
                timeout=self._timeout,
            )
        except self._http.RequestException as error:
            logger.warning("Reembolso de %s: sin respuesta de Mercado Pago (%s)", enmascarar(mp_payment_id), error.__class__.__name__)
            raise ErrorPasarelaReembolso(f"sin respuesta de Mercado Pago ({error.__class__.__name__})") from error

        estado = respuesta.status_code
        logger.info("Reembolso de %s: HTTP %s", enmascarar(mp_payment_id), estado)
        if estado in (200, 201):  # 200 = misma clave repetida: es el mismo reembolso, no uno nuevo
            datos = self._json(respuesta)
            return ResultadoPasarela(str(datos.get("id", "")), Decimal(str(datos.get("amount", "0"))))
        if estado >= 500 or estado in (401, 403, 408, 429):
            raise ErrorPasarelaReembolso(f"Mercado Pago respondió {estado}")
        datos = self._json(respuesta)
        if estado == 400 and self._es_estado_invalido(datos):
            return self._converger(mp_payment_id)
        raise RechazoPasarelaReembolso(str(datos.get("message") or f"HTTP {estado}")[:120])

    # -- convergencia: el 2063 NO se interpreta solo por su código; se consulta el pago y debe estar «refunded»
    def _converger(self, mp_payment_id: str) -> ResultadoPasarela:
        try:
            consulta = self._http.get(
                f"{BASE_URL}/v1/payments/{mp_payment_id}", headers=self._cabeceras(), timeout=self._timeout
            )
        except self._http.RequestException as error:
            raise ErrorPasarelaReembolso("no se pudo verificar el estado del pago tras el rechazo") from error
        if consulta.status_code >= 400:
            raise ErrorPasarelaReembolso(f"la consulta del pago respondió {consulta.status_code}")
        pago = self._json(consulta)
        if pago.get("status") != "refunded":
            raise RechazoPasarelaReembolso(f"el pago está en estado {pago.get('status')!r} y no admite reembolso")
        reembolsos = pago.get("refunds") or []
        ultimo = reembolsos[-1] if reembolsos else {}
        monto = pago.get("transaction_amount_refunded", ultimo.get("amount", 0))
        return ResultadoPasarela(str(ultimo.get("id", "")), Decimal(str(monto)), ya_reembolsado=True)

    @staticmethod
    def _json(respuesta: Any) -> dict[str, Any]:
        try:
            datos = respuesta.json()
        except ValueError:
            return {}
        return datos if isinstance(datos, dict) else {}

    @staticmethod
    def _es_estado_invalido(datos: dict[str, Any]) -> bool:
        return any(
            isinstance(causa, dict) and causa.get("code") == CODIGO_ESTADO_INVALIDO for causa in datos.get("cause") or []
        )


class ReembolsoSimulado:
    """Solo para pagos «dev-» fuera de producción: nunca llama a la red."""

    def reembolsar_total(self, mp_payment_id: str, monto: Decimal, clave_idempotencia: str) -> ResultadoPasarela:
        return ResultadoPasarela(f"dev-refund-{secrets.token_hex(8)}", Decimal(str(monto)))


class SelectorPasarelaReembolso:
    """Los ids reales van SIEMPRE a Mercado Pago; «dev-» solo se simula si el entorno no es producción."""

    def __init__(self, entorno: Callable[[], str], mercado_pago: PasarelaReembolso, simulado: PasarelaReembolso) -> None:
        self._entorno = entorno
        self._mercado_pago = mercado_pago
        self._simulado = simulado

    def para(self, mp_payment_id: str) -> PasarelaReembolso:
        return self._simulado if usa_pasarela_simulada(mp_payment_id, self._entorno()) else self._mercado_pago


# --- V18: anulación en origen de pagos pendientes -----------------------------------------------------------------
class AnulacionMercadoPago:
    """PUT /v1/payments/{id} con {"status": "cancelled"}: 200 = anulado; 400 con código 2018 = ya no es anulable.

    Verificado en el sandbox con una tarjeta «en proceso»; con PagoEfectivo NO se pudo verificar (el sandbox no deja
    crear pagos pendientes de ese método).
    """

    def __init__(self, cabeceras: Callable[[], dict[str, str]], timeout: tuple[float, float], http: Any = requests) -> None:
        self._cabeceras = cabeceras
        self._timeout = timeout
        self._http = http

    def anular(self, mp_payment_id: str) -> str:
        from app.modules.pagos.application.anulacion import ANULADO, NO_ANULABLE, ErrorPasarelaAnulacion

        try:
            respuesta = self._http.put(
                f"{BASE_URL}/v1/payments/{mp_payment_id}", headers=self._cabeceras(), json={"status": "cancelled"},
                timeout=self._timeout,
            )
        except self._http.RequestException as error:
            raise ErrorPasarelaAnulacion(f"sin respuesta de Mercado Pago ({error.__class__.__name__})") from error
        logger.info("Anulación de %s: HTTP %s", enmascarar(mp_payment_id), respuesta.status_code)
        if respuesta.status_code == 200:
            return ANULADO
        if respuesta.status_code == 400:
            try:
                causas = respuesta.json().get("cause") or []
            except ValueError:
                causas = []
            if any(isinstance(c, dict) and c.get("code") == 2018 for c in causas):
                return NO_ANULABLE
        raise ErrorPasarelaAnulacion(f"Mercado Pago respondió {respuesta.status_code}")


class AnulacionSimulada:
    """Solo para pagos «dev-» fuera de producción: nunca llama a la red."""

    def anular(self, mp_payment_id: str) -> str:
        from app.modules.pagos.application.anulacion import ANULADO

        return ANULADO


class SelectorAnulacionPasarela:
    """Mismo criterio que el reembolso: «dev-» solo se simula fuera de producción; en producción no se llama a nada."""

    def __init__(self, entorno: Callable[[], str], mercado_pago: Any, simulado: Any) -> None:
        self._entorno = entorno
        self._mercado_pago = mercado_pago
        self._simulado = simulado

    def para(self, mp_payment_id: str):
        from app.modules.pagos.domain.reembolso import ErrorReembolso

        try:
            return self._simulado if usa_pasarela_simulada(mp_payment_id, self._entorno()) else self._mercado_pago
        except ErrorReembolso:
            return None
