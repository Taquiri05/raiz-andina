"""Modelo de movimientos inmutables de existencias (RF-INV-07)."""
from datetime import datetime

from app.extensions import db
from app.core.domain.tiempo import ahora_columna


TIPOS_MOVIMIENTO_INVENTARIO = ("ENTRADA", "SALIDA_VENTA", "AJUSTE", "REVERSION")


class MovimientoInventario(db.Model):
    __tablename__ = "movimientos_inventario"
    __table_args__ = (
        db.UniqueConstraint("insumo_id", "pedido_id", "tipo", name="uq_movimiento_inventario_pedido"),
        db.Index("ix_movimiento_inventario_insumo_created", "insumo_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    insumo_id = db.Column(db.Integer, db.ForeignKey("insumos.id", ondelete="RESTRICT"), nullable=False)
    tipo = db.Column(db.Enum(*TIPOS_MOVIMIENTO_INVENTARIO, name="tipo_movimiento_inventario"), nullable=False)
    cantidad = db.Column(db.Numeric(10, 3), nullable=False)
    stock_resultante = db.Column(db.Numeric(10, 3), nullable=False)
    pedido_id = db.Column(db.Integer, db.ForeignKey("pedidos.id", ondelete="RESTRICT"), nullable=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=True)
    motivo = db.Column(db.String(200), nullable=True)
    # Costo por unidad (S/) de una ENTRADA; opcional. Las demás salidas se valorizan al promedio ponderado vigente.
    costo_unitario = db.Column(db.Numeric(12, 4), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)

    insumo = db.relationship("Insumo", lazy="joined")
    usuario = db.relationship("Usuario", lazy="joined")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "insumo_id": self.insumo_id,
            "insumo": self.insumo.nombre if self.insumo else None,
            "tipo": self.tipo,
            "cantidad": float(self.cantidad),
            "stock_resultante": float(self.stock_resultante),
            "pedido_id": self.pedido_id,
            "usuario_id": self.usuario_id,
            "motivo": self.motivo,
            "costo_unitario": float(self.costo_unitario) if self.costo_unitario is not None else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
