"""Modelo Producto — platillos del menú digital, uno por sede (RN-01)."""
from datetime import datetime

from app.extensions import db
from app.core.domain.tiempo import ahora_columna


class Producto(db.Model):
    __tablename__ = "productos"
    __table_args__ = (
        db.UniqueConstraint("sede_id", "nombre", name="uq_producto_sede_nombre"),
        db.Index("ix_productos_sede_activo_cat", "sede_id", "activo", "categoria_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    sede_id = db.Column(
        db.Integer,
        db.ForeignKey("sedes.id", ondelete="RESTRICT"),
        nullable=False,
    )
    nombre = db.Column(db.String(150), nullable=False)
    descripcion = db.Column(db.Text)
    precio = db.Column(db.Numeric(10, 2), nullable=False)
    imagen_url = db.Column(db.String(500))
    imagen_public_id = db.Column(db.String(150))
    activo = db.Column(db.Boolean, nullable=False, default=True)
    agotado_manual = db.Column(db.Boolean, nullable=False, default=False)
    agotado_auto = db.Column(db.Boolean, nullable=False, default=False)
    calificacion_promedio = db.Column(db.Numeric(2, 1), nullable=False, default=0)
    calificacion_total = db.Column(db.Integer, nullable=False, default=0)
    categoria_id = db.Column(
        db.Integer,
        db.ForeignKey("categorias.id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=ahora_columna, onupdate=ahora_columna
    )

    # Relación inversa
    detalles = db.relationship("DetallePedido", backref="producto", lazy="dynamic")

    @property
    def disponible(self) -> bool:
        """Disponibilidad real para pedir (RN-07, RF-MEN-02)."""
        return self.activo and not self.agotado_manual and not self.agotado_auto

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "sede_id": self.sede_id,
            "nombre": self.nombre,
            "descripcion": self.descripcion,
            "precio": float(self.precio),
            "imagen_url": self.imagen_url,
            "imagen_public_id": self.imagen_public_id,
            "activo": self.activo,
            "agotado_manual": self.agotado_manual,
            "agotado_auto": self.agotado_auto,
            "disponible": self.disponible,
            "categoria_id": self.categoria_id,
            "categoria": self.categoria.nombre if self.categoria else None,
        }

    def __repr__(self) -> str:
        return f"<Producto {self.nombre} S/{self.precio}>"
