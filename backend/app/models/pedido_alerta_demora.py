"""Modelo PedidoAlertaDemora — una alerta por pedido y estado (RF-PED-11, HU-25 CA2)."""
from datetime import datetime

from app.extensions import db
from app.core.domain.tiempo import ahora_columna


class PedidoAlertaDemora(db.Model):
    __tablename__ = "pedido_alertas_demora"
    __table_args__ = (
        db.UniqueConstraint("pedido_id", "estado", name="uq_alerta_demora_pedido_estado"),
        db.Index("ix_alerta_demora_sede_alertado", "sede_id", "alertado_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    pedido_id = db.Column(
        db.Integer, db.ForeignKey("pedidos.id", ondelete="RESTRICT"), nullable=False
    )
    sede_id = db.Column(
        db.Integer, db.ForeignKey("sedes.id", ondelete="RESTRICT"), nullable=False
    )
    estado = db.Column(db.String(20), nullable=False)
    umbral_min = db.Column(db.SmallInteger, nullable=False)
    alertado_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)
