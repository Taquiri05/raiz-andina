"""Modelo Receta — insumos requeridos por unidad de producto (RF-INV-02)."""
from app.extensions import db


class Receta(db.Model):
    __tablename__ = "recetas"

    producto_id = db.Column(db.Integer, db.ForeignKey("productos.id", ondelete="RESTRICT"), primary_key=True)
    insumo_id = db.Column(db.Integer, db.ForeignKey("insumos.id", ondelete="RESTRICT"), primary_key=True)
    cantidad = db.Column(db.Numeric(10, 3), nullable=False)

    insumo = db.relationship("Insumo", lazy="joined")
