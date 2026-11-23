"""Pago tardío (V18): un pago aprobado DESPUÉS de que su pedido se canceló.

El dinero entró (el pago queda CONFIRMADO) pero el pedido no revive: se devuelve. El reembolso corre DESPUÉS del
commit (dentro del request del webhook, con el tiempo de espera corto de la pasarela) y, si falla, lo recoge un job
periódico con tope de intentos. Los métodos que no se reembolsan automáticamente (PagoEfectivo) y los que agotan sus
intentos quedan «por devolver»: UNA sola alerta al administrador y la acción «Marcar devolución manual».

Usa `ServicioReembolsos` sin cambiar su contrato (orden de bloqueos pago → pedido).
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Callable, Protocol

from app.core.application import Clock
from app.core.domain.tiempo import a_columna
from app.modules.pagos.application.reembolso import ServicioReembolsos
from app.modules.pagos.domain.reembolso import (
    METODOS_REEMBOLSABLES,
    ORIGEN_PAGO_TARDIO,
    ErrorReembolso,
    evento_pago_por_devolver,
)

# Códigos de ErrorReembolso que NO se reintentan ni se alertan: otro camino ya resolvió el pago.
_RESUELTO_POR_OTRO = {"YA_REEMBOLSADO", "PAGO_NO_CONFIRMADO", "PAGO_NO_ENCONTRADO"}
# Se reintentan hasta el tope: fallos técnicos de la pasarela.
_REINTENTABLE = {"ERROR_PASARELA"}


class RepositorioPagoTardio(Protocol):
    def datos_pago(self, pago_id: int) -> dict[str, Any] | None: ...

    def incrementar_intentos(self, pago_id: int) -> int: ...

    def marcar_alerta_por_devolver(self, pago_id: int, instante: datetime) -> bool: ...

    def candidatos_reintento(self, max_intentos: int, confirmado_antes_de: datetime, limite: int) -> list[int]: ...


@dataclass(slots=True)
class ProcesarPagoTardio:
    repositorio: RepositorioPagoTardio
    reembolsos: ServicioReembolsos
    clock: Clock
    publicar: Callable[[str, dict[str, Any]], None]
    max_intentos: int

    def ejecutar(self, pago_id: int) -> str:
        """Devuelve 'reembolsado', 'reintentar', 'por_devolver' u 'omitido'. Nunca lanza por un fallo de negocio."""
        pago = self.repositorio.datos_pago(pago_id)
        if (
            pago is None
            or pago["canal"] != "ONLINE"
            or pago["estado"] != "CONFIRMADO"
            or pago["pedido_estado"] != "CANCELADO"
        ):
            return "omitido"
        if pago["metodo"] not in METODOS_REEMBOLSABLES:
            self._por_devolver(pago, "El método de pago no admite reembolso automático")
            return "por_devolver"
        try:
            self.reembolsos.reembolsar(pago_id, origen=ORIGEN_PAGO_TARDIO)
        except ErrorReembolso as error:
            if error.codigo in _RESUELTO_POR_OTRO:
                return "omitido"
            if error.codigo in _REINTENTABLE:
                intentos = self.repositorio.incrementar_intentos(pago_id)
                if intentos < self.max_intentos:
                    return "reintentar"
                self._por_devolver(pago, f"Se agotaron los {self.max_intentos} intentos de reembolso automático")
                return "por_devolver"
            # Rechazo de la pasarela, método no reembolsable o id de prueba en producción: no mejora al reintentar.
            self._por_devolver(pago, error.mensaje)
            return "por_devolver"
        return "reembolsado"

    def _por_devolver(self, pago: dict[str, Any], motivo: str) -> None:
        """UNA sola alerta por pago (UPDATE condicional): el job y el intento en línea nunca la repiten."""
        if self.repositorio.marcar_alerta_por_devolver(pago["id"], a_columna(self.clock.now())):
            evento = evento_pago_por_devolver(
                pago_id=pago["id"], pedido_id=pago["pedido_id"], codigo=pago["codigo"], sede_id=pago["sede_id"],
                monto=pago["monto"], metodo=pago["metodo"], motivo=motivo,
            )
            self.publicar(evento.nombre, dict(evento.datos))


@dataclass(slots=True)
class ReintentarReembolsosTardios:
    """Job periódico idempotente: reintenta los pagos tardíos reembolsables que aún no se devolvieron."""

    repositorio: RepositorioPagoTardio
    procesar: ProcesarPagoTardio
    clock: Clock
    max_intentos: int
    limite_por_ciclo: int = 20
    holgura_segundos: int = 60  # no choca con el intento en línea del webhook, que acaba de confirmar el pago

    def ejecutar(self) -> dict[str, int]:
        antes_de = a_columna(self.clock.now()) - timedelta(seconds=self.holgura_segundos)
        ids = self.repositorio.candidatos_reintento(self.max_intentos, antes_de, self.limite_por_ciclo)
        resumen = {"evaluados": len(ids), "reembolsados": 0, "reintentar": 0, "por_devolver": 0, "omitidos": 0}
        clave = {"reembolsado": "reembolsados", "reintentar": "reintentar", "por_devolver": "por_devolver", "omitido": "omitidos"}
        for pago_id in ids:
            resumen[clave[self.procesar.ejecutar(pago_id)]] += 1
        return resumen
