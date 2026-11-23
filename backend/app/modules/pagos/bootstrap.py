"""Composition root temporal del módulo Pagos."""
from app.bootstrap import build_core_dependencies
from app.extensions import db
from app.modules.pagos.application import ConfirmarPagoVerificado
from app.modules.pagos.infrastructure import SqlAlchemyPagosUnitOfWork


def crear_confirmador_pago() -> ConfirmarPagoVerificado:
    """Ensambla el caso de uso con dependencias de producción.

    Esta es la única ubicación de Pagos que conoce la extensión SQLAlchemy.
    Rutas, jobs y la fachada heredada solo invocan el caso de uso armado.
    """
    dependencias = build_core_dependencies()
    return ConfirmarPagoVerificado(
        uow_factory=lambda: SqlAlchemyPagosUnitOfWork(
            db.session, dependencias.event_publisher
        ),
        clock=dependencias.clock,
    )
