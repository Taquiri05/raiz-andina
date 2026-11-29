"""Anulación en origen de pagos PENDIENTE (V18, parte C): al cancelar un pedido con pago pendiente se pide a Mercado
Pago que lo anule, para que no pueda aprobarse después.

Reglas: la llamada se hace DESPUÉS del commit de la cancelación y nunca con bloqueos de pago o pedido tomados; es
best-effort con tiempo de espera corto: un fallo (timeout, red, 5xx) se registra sin tokens y NO impide la
cancelación; un 400 con código 2018 (el pago ya no es anulable, p. ej. se aprobó justo antes) NO es un error: se
registra y la ruta del pago tardío lo recoge.
"""
import logging
from dataclasses import dataclass
from typing import Any, Protocol

from app.modules.pagos.domain.reembolso import enmascarar

logger = logging.getLogger(__name__)
ANULADO = "anulado"
NO_ANULABLE = "no_anulable"


class ErrorPasarelaAnulacion(Exception):
    """Fallo técnico de la pasarela al anular (timeout, red, 5xx)."""


class PasarelaAnulacion(Protocol):
    def anular(self, mp_payment_id: str) -> str:
        """Devuelve ANULADO o NO_ANULABLE; lanza ErrorPasarelaAnulacion en un fallo técnico."""


class SelectorAnulacion(Protocol):
    def para(self, mp_payment_id: str) -> PasarelaAnulacion | None:
        """None si no se debe llamar a ninguna pasarela (p. ej. un id «dev-» en producción)."""


class RepositorioAnulacion(Protocol):
    def pagos_pendientes_de_pedido(self, pedido_id: int) -> list[dict[str, Any]]: ...


@dataclass(slots=True)
class AnularPagosPendientes:
    repositorio: RepositorioAnulacion
    selector: SelectorAnulacion

    def ejecutar(self, pedido_id: int) -> list[str]:
        """Intenta anular cada pago pendiente del pedido. NUNCA lanza: devuelve el resultado de cada intento."""
        resultados: list[str] = []
        try:
            pagos = self.repositorio.pagos_pendientes_de_pedido(pedido_id)
        except Exception as error:  # noqa: BLE001
            logger.warning("No se pudieron listar los pagos pendientes del pedido %s (%s)", pedido_id, error.__class__.__name__)
            return resultados
        for pago in pagos:
            etiqueta = enmascarar(pago["mp_payment_id"])
            try:
                pasarela = self.selector.para(pago["mp_payment_id"])
                if pasarela is None:
                    resultados.append("omitido")
                    continue
                resultado = pasarela.anular(pago["mp_payment_id"])
                if resultado == NO_ANULABLE:
                    logger.info("Pago %s ya no es anulable (se aprobó o resolvió antes); lo recoge la ruta tardía", etiqueta)
                else:
                    logger.info("Pago %s anulado en origen", etiqueta)
                resultados.append(resultado)
            except ErrorPasarelaAnulacion as error:
                logger.warning("No se pudo anular el pago %s en origen (%s).", etiqueta, type(error).__name__)
                resultados.append("error")
            except Exception as error:  # noqa: BLE001 - jamás impide la cancelación
                logger.warning("Fallo inesperado al anular el pago %s (%s)", etiqueta, error.__class__.__name__)
                resultados.append("error")
        return resultados
