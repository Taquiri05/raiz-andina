"""Incidente operativo que requiere decisión humana, sin reembolso automático."""
from datetime import datetime

from app.extensions import db
from app.core.domain.tiempo import ahora_columna


class IncidenteInventario(db.Model):
    __tablename__ = "incidentes_inventario"
    __table_args__ = (
        db.UniqueConstraint("pago_id", name="uq_incidente_inventario_pago"),
        db.Index("ix_incidente_inventario_sede_estado", "sede_id", "estado"),
    )

    id = db.Column(db.Integer, primary_key=True)
    sede_id = db.Column(db.Integer, db.ForeignKey("sedes.id", ondelete="RESTRICT"), nullable=False)
    pedido_id = db.Column(db.Integer, db.ForeignKey("pedidos.id", ondelete="RESTRICT"), nullable=False)
    pago_id = db.Column(db.Integer, db.ForeignKey("pagos.id", ondelete="RESTRICT"), nullable=False)
    estado = db.Column(db.Enum("PENDIENTE", "RESUELTO", name="estado_incidente_inventario"), nullable=False, default="PENDIENTE")
    motivo = db.Column(db.String(200), nullable=False)
    detalles = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)
    resuelto_at = db.Column(db.DateTime, nullable=True)
    resuelto_por = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=True)
