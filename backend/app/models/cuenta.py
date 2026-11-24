"""Modelo Cuenta — agrupa los pedidos en mesa de una atención (RN-17, ADR-13)."""
from sqlalchemy import text

from app.core.domain.tiempo import ahora_columna
from app.extensions import db


class Cuenta(db.Model):
    __tablename__ = "cuentas"
    __table_args__ = (
        # Última defensa de ESC-22: una sola cuenta ABIERTA por mesa. Las filas
        # CERRADAS devuelven NULL y MySQL no aplica unicidad entre NULL.
        db.Index(
            "uq_cuenta_abierta_por_mesa",
            text("(CASE WHEN estado = 'ABIERTA' THEN mesa_id END)"),
            unique=True,
        ),
        db.Index("ix_cuentas_sede_estado", "sede_id", "estado"),
        db.Index("ix_cuentas_mozo_estado", "mozo_id", "estado"),
        db.CheckConstraint(
            "estado <> 'CERRADA' OR cerrada_at IS NOT NULL", name="ck_cuenta_cerrada_con_fecha"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    sede_id = db.Column(db.Integer, db.ForeignKey("sedes.id", ondelete="RESTRICT"), nullable=False)
    mesa_id = db.Column(db.Integer, db.ForeignKey("mesa.id", ondelete="RESTRICT"), nullable=False)
    mozo_id = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False)
    reserva_id = db.Column(db.Integer, db.ForeignKey("reserva.id", ondelete="RESTRICT"), nullable=True)
    estado = db.Column(
        db.Enum("ABIERTA", "CERRADA", name="estado_cuenta"), nullable=False, default="ABIERTA"
    )
    total = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    abierta_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)
    cerrada_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=ahora_columna, onupdate=ahora_columna
    )
