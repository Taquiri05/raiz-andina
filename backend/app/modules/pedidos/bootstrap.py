"""Composition root del módulo Pedidos."""
from app.bootstrap import build_core_dependencies
from app.extensions import db

from .application.repetir import RepetirPedido
from .application.alerta_demora import AlertarPedidosDemorados, ListarAlertasDemoraDelDia
from .application.service import PedidosApplicationService
from .infrastructure import operaciones
from .infrastructure.alerta_demora import RelojLocal, SqlAlchemyAlertasDemoraUnitOfWork
from .infrastructure.repetir import LecturaPedidoSql, ProductosDeMenu
from .infrastructure.sedes import SedeDePedidosSql


def crear_cancelacion_comun():
    """Caso de uso común de cancelación (reembolso del administrador y cancelación del cliente)."""
    from app.modules.inventario.infrastructure.repositories import SqlAlchemyOperacionesInventario
    from app.modules.menu.bootstrap import crear_servicio_menu
    from app.services.auditoria_service import registrar_auditoria

    from .infrastructure.cancelacion_comun import CancelacionComunSql

    inventario = SqlAlchemyOperacionesInventario(db.session, crear_servicio_menu(), registrar_auditoria)
    return CancelacionComunSql(db.session, inventario.revertir_venta)


def crear_cancelar_pedido_cliente():
    from app.core.events import publish

    from .application.cancelar_cliente import CancelarPedidoCliente
    from .infrastructure.cancelacion import anular_pagos_pendientes_best_effort
    from .infrastructure.cancelar_cliente import ReembolsoDePedidoPagos, RepositorioCancelacionClienteSql

    return CancelarPedidoCliente(
        repositorio=RepositorioCancelacionClienteSql(db.session),
        cancelacion=crear_cancelacion_comun(),
        reembolsos=ReembolsoDePedidoPagos(),
        publicar=publish,
        anular_pagos_pendientes=anular_pagos_pendientes_best_effort,
    )


def crear_servicio_pedidos() -> PedidosApplicationService:
    """Conecta los casos de uso con el adaptador SQLAlchemy heredado."""
    return PedidosApplicationService(operaciones, SedeDePedidosSql())


def ejecutar_cancelacion_pedidos_vencidos() -> int:
    """Compone el adaptador de tarea sin exponerlo a presentación."""
    from .infrastructure.cancelacion import cancelar_pedidos_pago_vencido

    return cancelar_pedidos_pago_vencido()


def _fabrica_uow_alertas():
    publicador = build_core_dependencies().event_publisher
    return lambda: SqlAlchemyAlertasDemoraUnitOfWork(db.session, publicador)


def crear_alertador_pedidos_demorados() -> AlertarPedidosDemorados:
    """Ensambla el caso de uso que ejecuta el worker cada minuto."""
    return AlertarPedidosDemorados(_fabrica_uow_alertas(), RelojLocal())


def crear_consulta_alertas_demora() -> ListarAlertasDemoraDelDia:
    return ListarAlertasDemoraDelDia(_fabrica_uow_alertas(), RelojLocal())


def crear_repetir_pedido() -> RepetirPedido:
    """Caso de uso de solo lectura para repetir un pedido (HU-23)."""
    return RepetirPedido(LecturaPedidoSql(), ProductosDeMenu())
