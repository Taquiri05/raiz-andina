"""Modelo Calificacion — 1 a 5 estrellas de un cliente a un producto que compró (HU-16, RF-MEN-10, RN-14)."""
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func

from app.core.domain.tiempo import ahora_columna
from app.extensions import db


class Calificacion(db.Model):
    __tablename__ = "calificaciones"
    __table_args__ = (
        db.UniqueConstraint("usuario_id", "producto_id", name="uq_calificacion_usuario_producto"),
        db.CheckConstraint("estrellas BETWEEN 1 AND 5", name="ck_calificacion_estrellas"),
        db.Index("ix_calificaciones_producto", "producto_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(
        db.Integer, db.ForeignKey("usuarios.id", ondelete="RESTRICT", name="fk_calificacion_usuario"), nullable=False
    )
    producto_id = db.Column(
        db.Integer, db.ForeignKey("productos.id", ondelete="RESTRICT", name="fk_calificacion_producto"), nullable=False
    )
    estrellas = db.Column(db.SmallInteger, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)
    updated_at = db.Column(db.DateTime, nullable=False, default=ahora_columna, onupdate=ahora_columna)

    @staticmethod
    def resumen(producto_ids: list[int]) -> dict[int, tuple[float, int]]:
        """Promedio (1 decimal, redondeo hacia arriba en .x5) y total por producto, con UN solo GROUP BY (D6)."""
        if not producto_ids:
            return {}
        filas = (
            db.session.query(Calificacion.producto_id, func.avg(Calificacion.estrellas), func.count(Calificacion.id))
            .filter(Calificacion.producto_id.in_(producto_ids))
            .group_by(Calificacion.producto_id)
            .all()
        )
        return {
            pid: (float(Decimal(str(promedio)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)), int(total))
            for pid, promedio, total in filas
        }
