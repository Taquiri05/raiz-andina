"""Modelo Reserva — reservas de mesas realizadas por clientes."""
import hashlib
import hmac
import secrets
from datetime import datetime

from app.extensions import db
from app.core.domain.codigos import generar_codigo_reserva
from app.core.domain.tiempo import ahora_columna


class Reserva(db.Model):
    __tablename__ = "reserva"
    # Soporta la búsqueda/bloqueo por mesa y fecha en crear_reserva(). No es
    # una restricción de solapes: MySQL 8 no tiene exclusion constraints para
    # intervalos de tiempo (la decisión se documenta en scripts/README.md).
    __table_args__ = (
        db.Index("ix_reserva_mesa_fecha_estado_hora", "mesa_id", "fecha", "estado", "hora"),
        db.Index("ix_reserva_sede_fecha_estado", "sede_id", "fecha", "estado"),
        db.Index("ix_reserva_usuario_fecha", "usuario_id", "fecha"),
    )

    id = db.Column(db.Integer, primary_key=True)
    cliente_nombre = db.Column(db.String(100), nullable=False)
    cliente_contacto = db.Column(db.String(20), nullable=False)
    fecha = db.Column(db.Date, nullable=False)
    hora = db.Column(db.Time, nullable=False)
    num_personas = db.Column(db.SmallInteger, nullable=False)
    tipo_ocasion = db.Column(
        db.Enum("familiar", "romantica", "reunion", name="tipo_ocasion_reserva"),
        nullable=False,
    )
    estado = db.Column(
        db.Enum(
            "pendiente", "confirmada", "asistio", "completada", "cancelada",
            name="estado_reserva",
        ),
        nullable=False,
        default="pendiente",
    )
    codigo_confirmacion = db.Column(db.String(20), nullable=False, unique=True)
    mesa_id = db.Column(
        db.Integer,
        db.ForeignKey("mesa.id", ondelete="RESTRICT"),
        nullable=False,
    )
    sede_id = db.Column(
        db.Integer,
        db.ForeignKey("sedes.id", ondelete="RESTRICT"),
        nullable=False,
    )
    # Cliente registrado dueño de la reserva; NULL = invitado o reserva anterior a Clean 6.73.
    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id", ondelete="RESTRICT", name="fk_reserva_usuario"),
        nullable=True,
    )
    # SHA-256 del token de seguimiento del invitado (nunca se expone ni se guarda en claro).
    seguimiento_token_hash = db.Column(db.String(64), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)

    # Transiciones de estado válidas
    TRANSICIONES_VALIDAS = {
        "pendiente": ["confirmada", "cancelada"],
        "confirmada": ["asistio", "cancelada"],
        "asistio": ["completada"],
        "completada": [],
        "cancelada": [],
    }

    @staticmethod
    def generar_codigo() -> str:
        """Código de confirmación con formato RES-XXXX (las reservas antiguas conservan su prefijo POLL-)."""
        return generar_codigo_reserva()

    @staticmethod
    def generar_token_seguimiento() -> str:
        """32 bytes aleatorios para el seguimiento del invitado."""
        return secrets.token_urlsafe(32)

    @staticmethod
    def hash_token_seguimiento(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def validar_token_seguimiento(self, token: str | None) -> bool:
        """Compara en tiempo constante; sin hash guardado nunca valida."""
        if not token or not self.seguimiento_token_hash:
            return False
        return hmac.compare_digest(self.seguimiento_token_hash, self.hash_token_seguimiento(token))

    def puede_transicionar(self, nuevo_estado: str) -> bool:
        """Valida si la transición de estado es permitida."""
        return nuevo_estado in self.TRANSICIONES_VALIDAS.get(self.estado, [])

    def to_dict(self, include_mesa: bool = False) -> dict:
        data = {
            "id": self.id,
            "cliente_nombre": self.cliente_nombre,
            "cliente_contacto": self.cliente_contacto,
            "fecha": self.fecha.isoformat(),
            "hora": str(self.hora),
            "num_personas": self.num_personas,
            "tipo_ocasion": self.tipo_ocasion,
            "estado": self.estado,
            "codigo_confirmacion": self.codigo_confirmacion,
            "mesa_id": self.mesa_id,
            "sede_id": self.sede_id,
            "created_at": self.created_at.isoformat(),
        }
        if include_mesa and self.mesa:
            data["mesa"] = {"numero": self.mesa.numero, "capacidad": self.mesa.capacidad}
        return data

    def __repr__(self) -> str:
        return f"<Reserva {self.codigo_confirmacion} [{self.estado}]>"
