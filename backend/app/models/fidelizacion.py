"""Modelos de Fidelización: puntos, niveles y cupones (RF-FID, RN-08, RN-09, RN-10)."""
from app.core.domain.tiempo import ahora_columna
from app.extensions import db

NIVELES = ("BRONCE", "PLATA", "ORO")
TIPOS_MOVIMIENTO_PUNTOS = ("GANADO", "CANJEADO", "REVERTIDO", "AJUSTE")
TIPOS_DESCUENTO = ("MONTO", "PORCENTAJE")
ESTADOS_CUPON = ("DISPONIBLE", "USADO", "VENCIDO")


class CuentaFidelizacion(db.Model):
    """Una por cliente registrado; el invitado no tiene (RN-13)."""

    __tablename__ = "cuentas_fidelizacion"
    __table_args__ = (
        db.CheckConstraint("saldo_puntos >= 0", name="ck_fid_saldo_no_negativo"),
        db.CheckConstraint("puntos_12_meses >= 0", name="ck_fid_puntos_12m_no_negativo"),
    )

    usuario_id = db.Column(
        db.Integer, db.ForeignKey("usuarios.id", ondelete="RESTRICT"), primary_key=True
    )
    saldo_puntos = db.Column(db.Integer, nullable=False, default=0)
    puntos_12_meses = db.Column(db.Integer, nullable=False, default=0)
    nivel = db.Column(db.Enum(*NIVELES, name="nivel_fidelizacion"), nullable=False, default="BRONCE")
    nivel_actualizado_at = db.Column(db.DateTime)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=ahora_columna, onupdate=ahora_columna
    )


class CatalogoCupon(db.Model):
    """Catálogo de cupones canjeables, configurado por el Súper Administrador (RF-FID-05)."""

    __tablename__ = "catalogo_cupones"
    __table_args__ = (
        db.CheckConstraint("puntos_requeridos > 0", name="ck_catalogo_puntos_positivos"),
        db.CheckConstraint("valor > 0", name="ck_catalogo_valor_positivo"),
        db.CheckConstraint(
            "tipo_descuento <> 'PORCENTAJE' OR valor <= 100", name="ck_catalogo_porcentaje_maximo"
        ),
        db.CheckConstraint("vigencia_dias > 0", name="ck_catalogo_vigencia_positiva"),
    )

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(80), nullable=False)
    puntos_requeridos = db.Column(db.Integer, nullable=False)
    tipo_descuento = db.Column(db.Enum(*TIPOS_DESCUENTO, name="tipo_descuento_cupon"), nullable=False)
    valor = db.Column(db.Numeric(10, 2), nullable=False)
    monto_minimo_pedido = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    vigencia_dias = db.Column(db.SmallInteger, nullable=False)
    nivel_minimo = db.Column(
        db.Enum(*NIVELES, name="nivel_minimo_cupon"), nullable=False, default="BRONCE"
    )
    activo = db.Column(db.Boolean, nullable=False, default=True)


class Cupon(db.Model):
    """Cupón de un solo uso que pertenece a un cliente y vence (RN-10)."""

    __tablename__ = "cupones"
    __table_args__ = (db.Index("ix_cupones_usuario_estado", "usuario_id", "estado"),)

    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.CHAR(10), nullable=False, unique=True)
    catalogo_id = db.Column(
        db.Integer, db.ForeignKey("catalogo_cupones.id", ondelete="RESTRICT"), nullable=False
    )
    usuario_id = db.Column(
        db.Integer, db.ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False
    )
    estado = db.Column(
        db.Enum(*ESTADOS_CUPON, name="estado_cupon"), nullable=False, default="DISPONIBLE"
    )
    vence_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)

    catalogo = db.relationship("CatalogoCupon", lazy="joined")


class MovimientoPuntos(db.Model):
    """Libro de puntos. UNIQUE(pedido_id, tipo): un pedido no gana ni revierte dos veces."""

    __tablename__ = "movimientos_puntos"
    __table_args__ = (
        db.UniqueConstraint("pedido_id", "tipo", name="uq_movimiento_puntos_pedido_tipo"),
        db.Index("ix_movimientos_puntos_usuario_creado", "usuario_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(
        db.Integer, db.ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False
    )
    tipo = db.Column(db.Enum(*TIPOS_MOVIMIENTO_PUNTOS, name="tipo_movimiento_puntos"), nullable=False)
    puntos = db.Column(db.Integer, nullable=False)
    pedido_id = db.Column(db.Integer, db.ForeignKey("pedidos.id", ondelete="RESTRICT"))
    cupon_id = db.Column(db.Integer, db.ForeignKey("cupones.id", ondelete="RESTRICT"))
    descripcion = db.Column(db.String(150))
    created_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)
