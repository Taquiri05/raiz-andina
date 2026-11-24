"""Modelo Pago — intentos de pago de un pedido, vía Mercado Pago (RF-PAG)."""
from datetime import datetime

from app.extensions import db
from app.core.domain.tiempo import ahora_columna


class Pago(db.Model):
    __tablename__ = "pagos"
    __table_args__ = (
        db.Index("ix_pagos_estado_created_at", "estado", "created_at"),
        db.Index("ix_pagos_cuenta", "cuenta_id"),
        db.CheckConstraint(
            "canal <> 'PRESENCIAL' OR (cuenta_id IS NOT NULL AND mp_payment_id IS NULL)",
            name="ck_pago_presencial_con_cuenta",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    pedido_id = db.Column(
        db.Integer,
        db.ForeignKey("pedidos.id", ondelete="RESTRICT"),
        nullable=False,
    )
    metodo = db.Column(
        db.Enum("TARJETA", "YAPE", "PAGOEFECTIVO", "EFECTIVO", name="metodo_pago"),
        nullable=False,
    )
    # ONLINE = Mercado Pago (con webhook); PRESENCIAL = cobro manual en mesa.
    canal = db.Column(
        db.Enum("ONLINE", "PRESENCIAL", name="canal_pago"),
        nullable=False,
        default="ONLINE",
        server_default="ONLINE",
    )
    cuenta_id = db.Column(
        db.Integer, db.ForeignKey("cuentas.id", ondelete="RESTRICT"), nullable=True
    )
    monto = db.Column(db.Numeric(10, 2), nullable=False)
    estado = db.Column(
        db.Enum("PENDIENTE", "CONFIRMADO", "FALLIDO", "REEMBOLSADO", name="estado_pago"),
        nullable=False,
        default="PENDIENTE",
    )
    # ID de pago de Mercado Pago (`data.id` de la notificación) — único
    # para tarjeta, Yape y PagoEfectivo (database.md §3.5: Mercado Pago usa
    # un solo recurso /v1/payments para los 3, a diferencia de Culqi que
    # separaba charge_id/order_id).
    mp_payment_id = db.Column(db.String(60), unique=True, nullable=True)
    mp_refund_id = db.Column(db.String(60), unique=True, nullable=True)
    codigo_error = db.Column(db.String(60))
    intentos_conciliacion = db.Column(db.SmallInteger, nullable=False, default=0)
    comprobante_numero = db.Column(db.String(20), unique=True, nullable=True)
    # HU-29: instante del envío del comprobante por correo (NULL = no enviado).
    comprobante_enviado_at = db.Column(db.DateTime, nullable=True)
    # V18: intentos del job de reintento de reembolso de un pago tardío y marca de la alerta única «por devolver».
    reembolso_intentos = db.Column(db.SmallInteger, nullable=False, default=0, server_default="0")
    por_devolver_alertado_at = db.Column(db.DateTime, nullable=True)
    confirmado_at = db.Column(db.DateTime)
    reembolsado_at = db.Column(db.DateTime)
    reembolsado_por = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id", ondelete="RESTRICT"),
        nullable=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=ahora_columna, onupdate=ahora_columna
    )

    pedido = db.relationship("Pedido", backref="pagos")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "pedido_id": self.pedido_id,
            "metodo": self.metodo,
            "monto": float(self.monto),
            "estado": self.estado,
            "codigo_error": self.codigo_error,
            "comprobante_numero": self.comprobante_numero,
            "confirmado_at": self.confirmado_at.isoformat() if self.confirmado_at else None,
        }

    def __repr__(self) -> str:
        return f"<Pago pedido={self.pedido_id} {self.metodo} [{self.estado}]>"
