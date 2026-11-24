"""Modelo PedidoHistorialEstado — auditoría de cambios de estado de un pedido."""
from datetime import datetime

from app.extensions import db
from app.core.domain.tiempo import ahora_columna


class PedidoHistorialEstado(db.Model):
    __tablename__ = "pedido_historial_estados"

    id = db.Column(db.Integer, primary_key=True)
    pedido_id = db.Column(
        db.Integer,
        db.ForeignKey("pedidos.id", ondelete="CASCADE"),
        nullable=False,
    )
    estado_anterior = db.Column(
        db.Enum(
            "RECIBIDO", "EN_PREPARACION", "LISTO", "ENTREGADO", "CANCELADO",
            name="estado_anterior_historial",
        ),
        nullable=True,
    )
    estado_nuevo = db.Column(
        db.Enum(
            "RECIBIDO", "EN_PREPARACION", "LISTO", "ENTREGADO", "CANCELADO",
            name="estado_nuevo_historial",
        ),
        nullable=False,
    )
    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id", ondelete="RESTRICT"),
        nullable=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)

    pedido = db.relationship("Pedido", backref="historial_estados")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "pedido_id": self.pedido_id,
            "estado_anterior": self.estado_anterior,
            "estado_nuevo": self.estado_nuevo,
            "usuario_id": self.usuario_id,
            "created_at": self.created_at.isoformat(),
        }

    def __repr__(self) -> str:
        return f"<PedidoHistorialEstado pedido={self.pedido_id} {self.estado_anterior}->{self.estado_nuevo}>"
