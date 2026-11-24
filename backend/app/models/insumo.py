"""Modelo Insumo — existencias por sede (RF-INV-01/04)."""
from datetime import datetime

from app.extensions import db
from app.core.domain.tiempo import ahora_columna


UNIDADES_INSUMO = ("KG", "G", "L", "ML", "UNIDAD")


class Insumo(db.Model):
    __tablename__ = "insumos"
    __table_args__ = (
        db.UniqueConstraint("sede_id", "nombre", name="uq_insumo_sede_nombre"),
        db.Index("ix_insumos_sede_activo", "sede_id", "activo"),
    )

    id = db.Column(db.Integer, primary_key=True)
    sede_id = db.Column(db.Integer, db.ForeignKey("sedes.id", ondelete="RESTRICT"), nullable=False)
    nombre = db.Column(db.String(80), nullable=False)
    unidad = db.Column(db.Enum(*UNIDADES_INSUMO, name="unidad_insumo"), nullable=False)
    stock_actual = db.Column(db.Numeric(10, 3), nullable=False, default=0)
    stock_minimo = db.Column(db.Numeric(10, 3), nullable=False, default=0)
    activo = db.Column(db.Boolean, nullable=False, default=True)
    categoria = db.Column(db.String(40), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)
    updated_at = db.Column(db.DateTime, nullable=False, default=ahora_columna, onupdate=ahora_columna)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "sede_id": self.sede_id,
            "nombre": self.nombre,
            "unidad": self.unidad,
            "stock_actual": float(self.stock_actual),
            "stock_minimo": float(self.stock_minimo),
            "activo": self.activo,
            "categoria": self.categoria,
            "bajo_minimo": self.stock_actual <= self.stock_minimo,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
