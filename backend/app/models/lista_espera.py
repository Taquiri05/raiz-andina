"""Modelo ListaEspera — personas que esperan una mesa que hoy no hay (HU-38, RF-RES-05)."""
from app.extensions import db
from app.core.domain.tiempo import ahora_columna

ESTADOS_LISTA_ESPERA = ("ESPERANDO", "NOTIFICADO", "CONVERTIDA", "EXPIRADA", "CANCELADA")


class ListaEspera(db.Model):
    __tablename__ = "lista_espera"
    __table_args__ = (
        # Procesar liberaciones e inscribir: entradas de una sede y fecha por estado.
        db.Index("ix_lista_espera_sede_fecha_estado", "sede_id", "fecha", "estado"),
        db.CheckConstraint("num_personas > 0", name="ck_lista_espera_personas"),
        # Registrado: usuario_id. Invitado: nombre, contacto y hash del token de seguimiento.
        db.CheckConstraint(
            "usuario_id IS NOT NULL OR (cliente_nombre IS NOT NULL AND cliente_contacto IS NOT NULL "
            "AND token_hash IS NOT NULL)",
            name="ck_lista_espera_identidad",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    sede_id = db.Column(
        db.Integer, db.ForeignKey("sedes.id", ondelete="RESTRICT"), nullable=False
    )
    # Cliente registrado dueño de la entrada; NULL = invitado.
    usuario_id = db.Column(
        db.Integer, db.ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=True
    )
    cliente_nombre = db.Column(db.String(100), nullable=True)
    cliente_contacto = db.Column(db.String(20), nullable=True)
    # SHA-256 del token que se entrega una sola vez al invitado (mismo esquema que las reservas).
    token_hash = db.Column(db.String(64), nullable=True)
    fecha = db.Column(db.Date, nullable=False)
    hora = db.Column(db.Time, nullable=False)
    num_personas = db.Column(db.SmallInteger, nullable=False)
    tipo_ocasion = db.Column(
        db.Enum("familiar", "romantica", "reunion", name="tipo_ocasion_lista_espera"),
        nullable=False,
    )
    estado = db.Column(
        db.Enum(*ESTADOS_LISTA_ESPERA, name="estado_lista_espera"),
        nullable=False,
        default="ESPERANDO",
        server_default="ESPERANDO",
    )
    notificado_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)

    def __repr__(self) -> str:
        return f"<ListaEspera #{self.id} sede={self.sede_id} {self.fecha} {self.hora} [{self.estado}]>"
