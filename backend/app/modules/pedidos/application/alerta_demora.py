"""Casos de uso de la alerta de pedido demorado (HU-25, HU-35 CA1)."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Callable, Protocol, Self

from app.core.application import AfterCommitEvents, Clock
from app.core.domain.paginacion import Paginacion, pagina_de
from app.modules.pedidos.domain.demora import (
    PedidoEnCurso,
    esta_demorado,
    evento_pedido_demorado,
    minutos_de_demora,
)


class RepositorioAlertasDemora(Protocol):
    def pedidos_sin_alerta(self) -> list[PedidoEnCurso]:
        """Pedidos pagados, no finales y sin alerta para su estado actual."""

    def umbral_minutos(self, sede_id: int) -> int:
        """Umbral efectivo de la sede (parámetro propio, global o defecto)."""

    def registrar_si_nueva(
        self, pedido: PedidoEnCurso, umbral_min: int, alertado_at: datetime
    ) -> bool:
        """Persiste la alerta; False si ya existía para ese pedido y estado."""

    def listar_en_rango(
        self,
        sede_id: int | None,
        desde: datetime,
        hasta: datetime,
        paginacion: Paginacion | None = None,
    ) -> list[dict[str, Any]]: ...

    def contar_en_rango(self, sede_id: int | None, desde: datetime, hasta: datetime) -> int: ...


class AlertasDemoraUnitOfWork(Protocol):
    alertas: RepositorioAlertasDemora
    events: AfterCommitEvents

    def __enter__(self) -> Self: ...
    def __exit__(self, exc_type, exc_value, traceback) -> bool | None: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...


AlertasDemoraUowFactory = Callable[[], AlertasDemoraUnitOfWork]


@dataclass(slots=True)
class AlertarPedidosDemorados:
    """Detecta pedidos demorados y emite una sola alerta por pedido y estado.

    La alerta y el evento comparten la unidad de trabajo: el evento solo sale
    después del commit, y un rollback no deja alertas a medias.
    """

    uow_factory: AlertasDemoraUowFactory
    clock: Clock

    def ejecutar(self) -> int:
        ahora = self.clock.now()
        umbrales: dict[int, int] = {}
        emitidas = 0
        with self.uow_factory() as uow:
            for pedido in uow.alertas.pedidos_sin_alerta():
                if pedido.sede_id not in umbrales:
                    umbrales[pedido.sede_id] = uow.alertas.umbral_minutos(pedido.sede_id)
                umbral = umbrales[pedido.sede_id]
                if not esta_demorado(pedido, ahora, umbral):
                    continue
                if not uow.alertas.registrar_si_nueva(pedido, umbral, ahora):
                    continue
                uow.events.add(
                    evento_pedido_demorado(
                        pedido=pedido,
                        umbral_min=umbral,
                        demora_min=minutos_de_demora(pedido, ahora),
                        alertado_at=ahora,
                    )
                )
                emitidas += 1
            uow.commit()
        return emitidas


@dataclass(slots=True)
class ListarAlertasDemoraDelDia:
    """Consulta de solo lectura de las alertas emitidas hoy."""

    uow_factory: AlertasDemoraUowFactory
    clock: Clock

    def ejecutar(
        self, sede_id: int | None, paginacion: Paginacion | None = None
    ) -> list[dict[str, Any]] | dict[str, Any]:
        """Lista completa sin `paginacion`; con ella, `{items, total, page, page_size, pages}`."""
        ahora = self.clock.now()
        inicio = ahora.replace(hour=0, minute=0, second=0, microsecond=0)
        # Límite superior exclusivo: el inicio del día siguiente. No es "ahora" porque MySQL
        # redondea DATETIME(0) al segundo más cercano y una alerta recién creada puede quedar
        # guardada hasta 0,5 s en el futuro respecto de "ahora".
        fin = inicio + timedelta(days=1)
        with self.uow_factory() as uow:
            if paginacion is None:
                return uow.alertas.listar_en_rango(sede_id, inicio, fin)
            total = uow.alertas.contar_en_rango(sede_id, inicio, fin)
            items = uow.alertas.listar_en_rango(sede_id, inicio, fin, paginacion)
            return pagina_de(items, total, paginacion)
