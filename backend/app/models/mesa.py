"""Modelo Mesa — mesas físicas del restaurante."""
from app.extensions import db


class Mesa(db.Model):
    __tablename__ = "mesa"
    __table_args__ = (
        db.UniqueConstraint("sede_id", "numero", name="uq_mesa_sede_numero"),
        db.Index(
            "ix_mesa_sede_activo_tipo_capacidad",
            "sede_id",
            "activo",
            "tipo_ocasion",
            "capacidad",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    sede_id = db.Column(
        db.Integer,
        db.ForeignKey("sedes.id", ondelete="RESTRICT"),
        nullable=False,
    )
    numero = db.Column(db.Integer, nullable=False)
    capacidad = db.Column(db.SmallInteger, nullable=False)
    tipo_ocasion = db.Column(
        db.Enum("familiar", "romantica", "reunion", name="tipo_ocasion_mesa"),
        nullable=False,
    )
    activo = db.Column(db.Boolean, nullable=False, default=True)
    # Estado mostrado al Mozo (RN-20). La verdad para decidir conflictos sigue en
    # `reserva` y `cuentas`, consultadas con bloqueo de fila.
    estado = db.Column(
        db.Enum("LIBRE", "RESERVADA", "OCUPADA", name="estado_mesa"),
        nullable=False,
        default="LIBRE",
        server_default="LIBRE",
    )

    # Relación inversa: una mesa puede tener muchas reservas
    reservas = db.relationship("Reserva", backref="mesa", lazy="dynamic")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "sede_id": self.sede_id,
            "numero": self.numero,
            "capacidad": self.capacidad,
            "tipo_ocasion": self.tipo_ocasion,
            "activo": self.activo,
            "estado": self.estado,
        }

    def __repr__(self) -> str:
        return f"<Mesa #{self.numero} [{self.tipo_ocasion}] cap={self.capacidad}>"
