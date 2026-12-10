"""Repositorio SQLAlchemy del comprobante digital de pago (HU-29)."""
from contextlib import contextmanager
from datetime import datetime
from typing import Any

from sqlalchemy import and_, or_, select, update

from app.models.pago import Pago
from app.models.pedido import Pedido
from app.models.sede import Sede
from app.models.usuario import Usuario


class SqlAlchemyRepositorioComprobantes:
    def __init__(self, session: Any) -> None:
        self._session = session

    @contextmanager
    def transaccion(self):
        # Cierra la lectura implícita previa: la transacción nueva empieza limpia.
        if self._session().in_transaction():
            self._session.commit()
        with self._session.begin():
            yield

    def pago_comprobable_de_pedido(self, pedido_id: int) -> dict[str, Any] | None:
        fila = self._session.execute(
            select(Pago.id)
            .join(Pedido, Pedido.id == Pago.pedido_id)
            .where(
                Pago.pedido_id == pedido_id,
                Pago.estado.in_(("CONFIRMADO", "REEMBOLSADO")),
                or_(
                    # ONLINE: pedidos a distancia; PRESENCIAL: cobro en mesa (RF-PAG-07), con su cuenta.
                    and_(Pago.canal == "ONLINE", Pedido.modalidad != "EN_MESA"),
                    and_(Pago.canal == "PRESENCIAL", Pedido.modalidad == "EN_MESA"),
                ),
            )
            .order_by(Pago.confirmado_at.desc(), Pago.id.desc())
            .limit(1)
        ).first()
        return None if fila is None else {"id": fila[0]}

    def asignar_numero(self, pago_id: int, numero: str) -> str:
        # UPDATE condicional: dos peticiones simultáneas no pueden chocar con la UNIQUE porque el
        # número es determinista y la segunda no cambia nada.
        self._session.execute(
            update(Pago).where(Pago.id == pago_id, Pago.comprobante_numero.is_(None)).values(comprobante_numero=numero)
        )
        return self._session.execute(select(Pago.comprobante_numero).where(Pago.id == pago_id)).scalar_one()

    def datos_del_pago(self, pago_id: int) -> dict[str, Any] | None:
        pago = self._session.get(Pago, pago_id)
        if pago is None:
            return None
        self._session.refresh(pago)
        pedido = pago.pedido
        sede = self._session.get(Sede, pedido.sede_id)
        return {
            "id": pago.id,
            "numero": pago.comprobante_numero,
            "estado": pago.estado,
            "metodo": pago.metodo,
            "fecha_pago": pago.confirmado_at or pedido.pagado_at or pago.created_at,
            "fecha_reembolso": pago.reembolsado_at,
            "pedido_codigo": pedido.codigo,
            "pedido_estado": pedido.estado,
            "modalidad": pedido.modalidad,
            "sede_nombre": sede.nombre if sede else "",
            "sede_direccion": sede.direccion if sede else "",
            "subtotal": pedido.subtotal,
            "descuento": pedido.descuento,
            "costo_delivery": pedido.costo_delivery,
            "total": pedido.total,
            "lineas": [
                {"nombre_producto": d.nombre_producto, "cantidad": d.cantidad, "precio_unitario": d.precio_unitario}
                for d in sorted(pedido.detalles, key=lambda d: d.id)
            ],
        }

    def bloquear_para_envio(self, pago_id: int) -> dict[str, Any] | None:
        pago = self._session.execute(select(Pago).where(Pago.id == pago_id).with_for_update()).scalar_one_or_none()
        if pago is None:
            return None
        self._session.refresh(pago)
        pedido = pago.pedido
        destinatario = pedido.invitado_email
        if not destinatario and pedido.usuario_id:
            usuario = self._session.get(Usuario, pedido.usuario_id)
            if usuario and usuario.rol == "CLIENTE":
                destinatario = usuario.email
        return {
            "canal": pago.canal,
            "modalidad": pedido.modalidad,
            "estado": pago.estado,
            "comprobante_enviado_at": pago.comprobante_enviado_at,
            "destinatario": destinatario,
        }

    def marcar_enviado(self, pago_id: int, instante: datetime) -> None:
        self._session.execute(update(Pago).where(Pago.id == pago_id).values(comprobante_enviado_at=instante))
