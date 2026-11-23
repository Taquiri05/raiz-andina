"""Repositorios SQLAlchemy para los casos de uso completos de Pagos."""
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy.exc import IntegrityError

from app.models.pago import Pago
from app.models.pedido import Pedido
from app.models.usuario import Usuario
from app.models.webhook_evento import WebhookEvento

from .repositories import SqlAlchemyRepositorioPagos


class SqlAlchemyRepositorioPedidos:
    """Lectura de pedidos necesaria para cobrar de forma segura."""

    def __init__(self, session: Any) -> None:
        self._session = session

    def obtener(self, pedido_id: int) -> Pedido | None:
        return self._session.get(Pedido, pedido_id)


class SqlAlchemyRepositorioUsuarios:
    """Lectura mínima de correos de clientes autenticados."""

    def __init__(self, session: Any) -> None:
        self._session = session

    def obtener(self, usuario_id: int) -> Usuario | None:
        return self._session.get(Usuario, usuario_id)


class SqlAlchemyRepositorioPagosOperativo(SqlAlchemyRepositorioPagos):
    """Repositorio de intentos, conciliación y serialización HTTP."""

    def crear_intento(
        self,
        *,
        pedido_id: int,
        metodo: str,
        monto: Decimal,
        mp_payment_id: str | None,
        exitoso: bool | None,
        codigo_error: str | None,
    ) -> Pago:
        pago = Pago(
            pedido_id=pedido_id,
            metodo=metodo,
            monto=monto,
            estado="FALLIDO" if exitoso is False else "PENDIENTE",
            codigo_error=(codigo_error or "error_pasarela_pago")
            if exitoso is False
            else None,
        )
        if mp_payment_id is not None:
            pago.mp_payment_id = str(mp_payment_id)
        self._session.add(pago)
        return pago

    def serializar(self, pago: Pago) -> dict:
        return pago.to_dict()

    def obtener_por_id_para_actualizar(self, pago_id: int) -> Pago | None:
        return Pago.query.filter_by(id=pago_id).with_for_update().first()

    def listar_pendientes_para_conciliar(
        self, limite: datetime, max_intentos: int
    ) -> list[int]:
        return [
            pago_id
            for (pago_id,) in self._session.query(Pago.id)
            .filter(
                Pago.estado == "PENDIENTE",
                Pago.created_at <= limite,
                Pago.mp_payment_id.isnot(None),
                # Los cobros presenciales no tienen nada que consultar en Mercado Pago.
                Pago.canal == "ONLINE",
                Pago.intentos_conciliacion < max_intentos,
            )
            .order_by(Pago.created_at, Pago.id)
            .all()
        ]


    def mp_payment_id_pendiente_de_pedido(self, codigo_pedido: str) -> str | None:
        return (
            self._session.query(Pago.mp_payment_id)
            .join(Pedido, Pedido.id == Pago.pedido_id)
            .filter(
                Pedido.codigo == codigo_pedido,
                Pago.estado == "PENDIENTE",
                Pago.canal == "ONLINE",
                Pago.mp_payment_id.isnot(None),
            )
            .order_by(Pago.created_at.desc(), Pago.id.desc())
            .limit(1)
            .scalar()
        )


class SqlAlchemyRepositorioWebhooks:
    """Registro UQ de webhooks para idempotencia entre réplicas."""

    def __init__(self, session: Any) -> None:
        self._session = session

    def existe(self, evento_id: str) -> bool:
        return (
            self._session.query(WebhookEvento)
            .filter_by(evento_id=evento_id)
            .first()
            is not None
        )

    def registrar_si_nuevo(
        self, evento_id: str, tipo: str, payload: dict, error: str | None
    ) -> bool:
        """Usa un savepoint para traducir solo la UQ esperada en duplicado."""
        try:
            with self._session.begin_nested():
                self._session.add(
                    WebhookEvento(
                        evento_id=evento_id,
                        tipo=tipo,
                        payload=payload,
                        procesado=False,
                        error=error,
                    )
                )
                self._session.flush()
            return True
        except IntegrityError:
            return False

    def obtener_para_actualizar(self, evento_id: str) -> WebhookEvento | None:
        return (
            self._session.query(WebhookEvento)
            .filter_by(evento_id=evento_id)
            .with_for_update()
            .first()
        )
