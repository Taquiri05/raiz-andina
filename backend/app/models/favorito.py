"""Modelo Favorito — producto marcado por un cliente registrado (HU-15, RF-MEN-09)."""
from app.core.domain.tiempo import ahora_columna
from app.extensions import db


class Favorito(db.Model):
    __tablename__ = "favoritos"
    __table_args__ = (db.Index("ix_favoritos_producto", "producto_id"),)

    usuario_id = db.Column(
        db.Integer, db.ForeignKey("usuarios.id", ondelete="CASCADE", name="fk_favorito_usuario"), primary_key=True
    )
    producto_id = db.Column(
        db.Integer, db.ForeignKey("productos.id", ondelete="CASCADE", name="fk_favorito_producto"), primary_key=True
    )
    created_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)
