"""Modelo RecomendacionDia — plato recomendado de una sede para un día (HU-14, RF-MEN-08)."""
from app.extensions import db


class RecomendacionDia(db.Model):
    __tablename__ = "recomendaciones_dia"
    __table_args__ = (
        db.UniqueConstraint("sede_id", "fecha", name="uq_recomendacion_sede_fecha"),
        db.Index("ix_recomendaciones_dia_producto", "producto_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    sede_id = db.Column(
        db.Integer, db.ForeignKey("sedes.id", ondelete="RESTRICT", name="fk_recomendacion_sede"), nullable=False
    )
    producto_id = db.Column(
        db.Integer, db.ForeignKey("productos.id", ondelete="RESTRICT", name="fk_recomendacion_producto"), nullable=False
    )
    fecha = db.Column(db.Date, nullable=False)
