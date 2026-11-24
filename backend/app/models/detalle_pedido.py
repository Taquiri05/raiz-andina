"""Modelo DetallePedido — ítems individuales de un pedido (precio congelado, RN-04)."""
from app.extensions import db


class DetallePedido(db.Model):
    __tablename__ = "pedido_detalles"

    id = db.Column(db.Integer, primary_key=True)
    pedido_id = db.Column(
        db.Integer,
        db.ForeignKey("pedidos.id", ondelete="CASCADE"),
        nullable=False,
    )
    producto_id = db.Column(
        db.Integer,
        db.ForeignKey("productos.id", ondelete="RESTRICT"),
        nullable=False,
    )
    nombre_producto = db.Column(db.String(100), nullable=False)
    precio_unitario = db.Column(db.Numeric(10, 2), nullable=False)
    cantidad = db.Column(db.SmallInteger, nullable=False)
    nota = db.Column(db.String(150))

    @property
    def subtotal(self) -> float:
        """Calcula el subtotal del ítem (cantidad × precio unitario)."""
        return float(self.cantidad) * float(self.precio_unitario)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "producto_id": self.producto_id,
            "nombre_producto": self.nombre_producto,
            "cantidad": self.cantidad,
            "precio_unitario": float(self.precio_unitario),
            "subtotal": self.subtotal,
            "nota": self.nota,
        }

    def __repr__(self) -> str:
        return f"<DetallePedido pedido={self.pedido_id} producto={self.producto_id} x{self.cantidad}>"
