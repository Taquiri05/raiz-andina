"""Modelo Pedido — pedidos de delivery/recojo (RF-PED)."""
import hashlib
import hmac
import secrets
from datetime import datetime

from app.extensions import db
from app.core.domain.codigos import ALFABETO_CODIGO
from app.core.domain.tiempo import ahora_columna


# 31 símbolos ^ 6 ≈ 887 millones de combinaciones; el seguimiento sigue protegido además por límite de intentos.
PREFIJO_CODIGO = "RAIZ-"
LARGO_SUFIJO_CODIGO = 6


class Pedido(db.Model):
    __tablename__ = "pedidos"
    __table_args__ = (
        db.Index("ix_pedidos_sede_modalidad_enviado", "sede_id", "modalidad", "enviado_cocina_at"),
        db.Index("ix_pedidos_cuenta", "cuenta_id"),
        db.Index("ix_pedidos_sede_created", "sede_id", "created_at"),
        db.Index("ix_pedidos_usuario_created", "usuario_id", "created_at"),
        db.Index("ix_pedidos_estado_pago_created", "estado_pago", "created_at"),
        db.CheckConstraint(
            "(modalidad = 'EN_MESA') = (mesa_id IS NOT NULL)", name="ck_pedido_mesa_segun_modalidad"
        ),
        db.CheckConstraint(
            "modalidad <> 'EN_MESA' OR costo_delivery = 0", name="ck_pedido_mesa_sin_delivery"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(12), nullable=False, unique=True)
    checkout_clave = db.Column(db.String(64), unique=True, nullable=True)
    checkout_huella = db.Column(db.String(64), nullable=True)
    sede_id = db.Column(
        db.Integer,
        db.ForeignKey("sedes.id", ondelete="RESTRICT"),
        nullable=False,
    )
    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id", ondelete="RESTRICT"),
        nullable=True,
    )
    # El token crudo nunca se persiste: solo se entrega una vez al invitado
    # cuando crea el pedido y desde entonces se compara contra este SHA-256.
    seguimiento_token_hash = db.Column(db.String(64), nullable=True)
    invitado_nombre = db.Column(db.String(100))
    invitado_telefono = db.Column(db.String(20))
    invitado_email = db.Column(db.String(120))
    modalidad = db.Column(db.Enum("DELIVERY", "RECOJO", "EN_MESA", name="modalidad_pedido"), nullable=False)
    direccion_entrega = db.Column(db.String(250))
    referencia = db.Column(db.String(200))
    notas = db.Column(db.String(300))
    estado = db.Column(
        db.Enum(
            "RECIBIDO", "EN_PREPARACION", "LISTO", "ENTREGADO", "CANCELADO",
            name="estado_pedido",
        ),
        nullable=False,
        default="RECIBIDO",
    )
    estado_pago = db.Column(
        db.Enum("PENDIENTE", "CONFIRMADO", "FALLIDO", "REEMBOLSADO", name="estado_pago_pedido"),
        nullable=False,
        default="PENDIENTE",
    )
    subtotal = db.Column(db.Numeric(10, 2), nullable=False)
    descuento = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    costo_delivery = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    total = db.Column(db.Numeric(10, 2), nullable=False)
    # Un cupón por pedido (RN-10): único y con FK hacia `cupones` (Fidelización).
    cupon_id = db.Column(
        db.Integer, db.ForeignKey("cupones.id", ondelete="RESTRICT"), unique=True, nullable=True
    )
    # Atención en mesa (ADR-13): nulos en delivery y recojo.
    mesa_id = db.Column(db.Integer, db.ForeignKey("mesa.id", ondelete="RESTRICT"), nullable=True)
    mozo_id = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=True)
    cuenta_id = db.Column(db.Integer, db.ForeignKey("cuentas.id", ondelete="RESTRICT"), nullable=True)
    enviado_cocina_at = db.Column(db.DateTime)
    tiempo_estimado_min = db.Column(db.SmallInteger)
    pagado_at = db.Column(db.DateTime)
    estado_cambiado_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)
    entregado_at = db.Column(db.DateTime)
    cancelado_motivo = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=ahora_columna, onupdate=ahora_columna
    )

    # Relación 1:N con ítems del pedido
    detalles = db.relationship(
        "DetallePedido",
        backref="pedido",
        lazy="joined",
        cascade="all, delete-orphan",
    )

    # Transiciones de estado válidas (RF-PED-04): siempre hacia adelante en
    # el orden RECIBIDO → EN_PREPARACION → LISTO → ENTREGADO, o a CANCELADO
    # desde cualquiera de los tres primeros. El flujo legado de
    # `takeaway_service.actualizar_estado_pedido` restringe la cancelación
    # a solo RECIBIDO con su propia validación explícita (RN-05), así que
    # ampliar este diccionario no afecta ese comportamiento.
    TRANSICIONES_VALIDAS = {
        "RECIBIDO": ["EN_PREPARACION", "CANCELADO"],
        "EN_PREPARACION": ["LISTO", "CANCELADO"],
        "LISTO": ["ENTREGADO", "CANCELADO"],
        "ENTREGADO": [],
        "CANCELADO": [],
    }

    @staticmethod
    def generar_codigo() -> str:
        """Código público único (clave de seguimiento): RAIZ- + 6 caracteres sin ambiguos (sin 0, O, 1, I, L)."""
        sufijo = "".join(secrets.choice(ALFABETO_CODIGO) for _ in range(LARGO_SUFIJO_CODIGO))
        return f"{PREFIJO_CODIGO}{sufijo}"

    @staticmethod
    def generar_token_seguimiento() -> str:
        """Genera 32 bytes aleatorios codificados para el seguimiento invitado."""
        return secrets.token_urlsafe(32)

    @staticmethod
    def hash_token_seguimiento(token: str) -> str:
        """Obtiene el SHA-256 hex del token que puede persistirse en la BD."""
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def validar_token_seguimiento(self, token: str | None) -> bool:
        """Valida un token de seguimiento sin comparación sensible al tiempo."""
        if not token or not self.seguimiento_token_hash:
            return False
        return hmac.compare_digest(
            self.seguimiento_token_hash,
            self.hash_token_seguimiento(token),
        )

    def puede_transicionar(self, nuevo_estado: str) -> bool:
        """Valida si la transición de estado es permitida (RN-05)."""
        return nuevo_estado in self.TRANSICIONES_VALIDAS.get(self.estado, [])

    def to_dict(self, include_detalles: bool = True) -> dict:
        data = {
            "id": self.id,
            "codigo": self.codigo,
            "sede_id": self.sede_id,
            "usuario_id": self.usuario_id,
            "invitado_nombre": self.invitado_nombre,
            "invitado_telefono": self.invitado_telefono,
            "invitado_email": self.invitado_email,
            "modalidad": self.modalidad,
            "direccion_entrega": self.direccion_entrega,
            "referencia": self.referencia,
            "notas": self.notas,
            "estado": self.estado,
            "estado_pago": self.estado_pago,
            "subtotal": float(self.subtotal),
            "descuento": float(self.descuento),
            "costo_delivery": float(self.costo_delivery),
            "total": float(self.total),
            "tiempo_estimado_min": self.tiempo_estimado_min,
            "estado_cambiado_at": self.estado_cambiado_at.isoformat()
            if self.estado_cambiado_at
            else None,
            "entregado_at": self.entregado_at.isoformat() if self.entregado_at else None,
            "cancelado_motivo": self.cancelado_motivo,
            "created_at": self.created_at.isoformat(),
        }
        if include_detalles:
            data["items"] = [d.to_dict() for d in self.detalles]
        return data

    def __repr__(self) -> str:
        return f"<Pedido {self.codigo} [{self.estado}]>"
