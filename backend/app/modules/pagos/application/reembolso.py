"""Caso de uso del reembolso de pagos (HU-30, RF-PAG-06) y de la cancelación con reembolso (HU-24 CA2).

ORDEN DE BLOQUEOS ÚNICO: primero el PAGO, después el PEDIDO (siempre en ese orden). La llamada a la pasarela
se hace con ambos bloqueos tomados y con tiempo de espera corto; si falla no cambia nada y no se publica nada.
"""
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Callable, Protocol

from app.core.application import Clock
from app.core.domain import DomainEvent
from app.core.domain.tiempo import a_columna
from app.modules.pagos.domain.reembolso import (
    ErrorReembolso,
    clave_idempotencia,
    efecto_en_pedido,
    enmascarar,
    error_pasarela,
    evaluar_elegibilidad,
    evento_pago_reembolsado,
    pago_no_encontrado,
    pedido_no_cancelable,
    reembolso_rechazado,
    transicion_invalida,
    validar_motivo,
)


class ErrorPasarelaReembolso(Exception):
    """Fallo técnico de la pasarela (timeout, red, 5xx): reintentable, sin cambios."""


class RechazoPasarelaReembolso(Exception):
    """La pasarela rechazó el reembolso por una razón de negocio."""


@dataclass(frozen=True)
class ResultadoPasarela:
    reembolso_id: str
    monto: Decimal
    ya_reembolsado: bool = False  # convergencia: la pasarela ya lo tenía reembolsado (verificado)


class PasarelaReembolso(Protocol):
    def reembolsar_total(self, mp_payment_id: str, monto: Decimal, clave_idempotencia: str) -> ResultadoPasarela: ...


class SelectorPasarelaReembolso(Protocol):
    def para(self, mp_payment_id: str) -> PasarelaReembolso:
        """Elige el adaptador (simulado solo para ids «dev-» fuera de producción)."""


class RepositorioReembolsos(Protocol):
    def transaccion(self) -> AbstractContextManager[None]: ...

    def bloquear_pago(self, pago_id: int) -> dict[str, Any] | None:
        """SELECT ... FOR UPDATE del pago (id, pedido_id, estado, canal, metodo, monto, mp_payment_id)."""

    def bloquear_pedido(self, pedido_id: int) -> dict[str, Any] | None:
        """SELECT ... FOR UPDATE del pedido (id, codigo, sede_id, estado, modalidad)."""

    def sede_del_pago(self, pago_id: int) -> int | None:
        """Sede del pedido del pago, sin bloquear (para el alcance del administrador)."""

    def marcar_reembolsado(self, pago_id: int, reembolso_id: str, instante: datetime, usuario_id: int | None) -> None: ...

    def marcar_pedido_reembolsado(self, pedido_id: int) -> None: ...


class CancelacionDePedido(Protocol):
    def cancelar(self, pedido_id: int, motivo: str, actor_id: int | None, revertir_stock: bool) -> dict[str, Any]:
        """Cancela dentro de la transacción actual (sin commit) y devuelve el payload de `pedido_estado_cambiado`."""


AuditarReembolso = Callable[..., None]
PublicarEvento = Callable[[str, dict[str, Any]], None]


@dataclass(slots=True)
class ServicioReembolsos:
    repositorio: RepositorioReembolsos
    selector: SelectorPasarelaReembolso
    cancelacion: CancelacionDePedido
    clock: Clock
    publicar: PublicarEvento
    auditar: AuditarReembolso

    def reembolsar(
        self,
        pago_id: int,
        *,
        origen: str,
        usuario_id: int | None = None,
        sede_alcance: int | None = None,
        motivo: str | None = None,
        exigir_pedido_recibido: bool = False,
        exigir_estado_cancelable: bool = False,
    ) -> dict[str, Any]:
        motivo = validar_motivo(motivo)
        if sede_alcance is not None:
            sede_pago = self.repositorio.sede_del_pago(pago_id)
            if sede_pago is None or sede_pago != sede_alcance:
                raise pago_no_encontrado()  # 404 uniforme para el pago de otra sede

        eventos: list[tuple[str, dict[str, Any]]] = []
        with self.repositorio.transaccion():
            pago = self.repositorio.bloquear_pago(pago_id)  # 1.º el PAGO
            if pago is None:
                raise pago_no_encontrado()
            pedido = self.repositorio.bloquear_pedido(pago["pedido_id"])  # 2.º el PEDIDO
            if pedido is None:
                raise pago_no_encontrado()
            if sede_alcance is not None and pedido["sede_id"] != sede_alcance:
                raise pago_no_encontrado()
            evaluar_elegibilidad(pago, pedido["modalidad"])
            if exigir_pedido_recibido and pedido["estado"] != "RECIBIDO":
                raise pedido_no_cancelable()
            if exigir_estado_cancelable and pedido["estado"] not in ("RECIBIDO", "EN_PREPARACION", "LISTO"):
                # V18b: el PATCH a CANCELADO no puede terminar reembolsando sin cancelar (el estado cambió entre medias).
                raise transicion_invalida(pedido["estado"])
            efecto = efecto_en_pedido(pedido["estado"])
            monto = Decimal(str(pago["monto"]))

            resultado = self._reembolsar_en_pasarela(pago, monto)
            if Decimal(str(resultado.monto)) != monto:
                # El dinero devuelto no coincide con el del pago: no se marca nada y queda para revisión manual.
                raise error_pasarela("el monto reembolsado no coincide con el del pago")

            ahora = a_columna(self.clock.now())
            self.repositorio.marcar_reembolsado(pago_id, resultado.reembolso_id, ahora, usuario_id)
            self.repositorio.marcar_pedido_reembolsado(pedido["id"])
            estado_pedido_final = pedido["estado"]
            if efecto.cancela:
                texto = f"Reembolsado: {motivo}" if motivo else "Reembolsado"
                datos_cancelacion = self.cancelacion.cancelar(
                    pedido["id"], texto[:200], usuario_id, efecto.revierte_stock
                )
                estado_pedido_final = "CANCELADO"
                eventos.append(("pedido_estado_cambiado", datos_cancelacion))
            evento = evento_pago_reembolsado(
                pago_id=pago_id, pedido_id=pedido["id"], codigo=pedido["codigo"],
                sede_id=pedido["sede_id"], monto=monto, origen=origen,
            )
            eventos.append((evento.nombre, dict(evento.datos)))

        # Ya confirmado: eventos UNA sola vez y auditoría (RN-16, acciones del administrador).
        for nombre, datos in eventos:
            self.publicar(nombre, datos)
        if usuario_id is not None:
            self.auditar(
                usuario_id, pedido["sede_id"], "REEMBOLSAR", "pagos", pago_id,
                {"estado": "CONFIRMADO", "monto": float(monto)},
                {
                    "estado": "REEMBOLSADO",
                    "monto": float(monto),
                    "pedido_id": pedido["id"],
                    "motivo": motivo,
                    "estado_pedido_previo": pedido["estado"],
                    "reembolso_id": enmascarar(resultado.reembolso_id),
                },
            )
        return {
            "pago": {"id": pago_id, "estado": "REEMBOLSADO", "monto": float(monto),
                     "reembolso_id": enmascarar(resultado.reembolso_id), "reembolsado_at": ahora.isoformat()},
            "pedido": {"id": pedido["id"], "codigo": pedido["codigo"], "estado": estado_pedido_final,
                       "estado_pago": "REEMBOLSADO"},
            "origen": origen,
        }

    def _reembolsar_en_pasarela(self, pago: dict[str, Any], monto: Decimal) -> ResultadoPasarela:
        pasarela = self.selector.para(pago["mp_payment_id"])
        try:
            return pasarela.reembolsar_total(pago["mp_payment_id"], monto, clave_idempotencia(pago["id"]))
        except RechazoPasarelaReembolso as error:
            raise reembolso_rechazado(str(error)) from error
        except ErrorPasarelaReembolso as error:
            raise error_pasarela(str(error)) from error
