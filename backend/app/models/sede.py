"""Modelo Sede — sedes de la cadena Raíz Andina."""
from datetime import datetime

from app.extensions import db
from app.core.domain.tiempo import ahora_columna


class Sede(db.Model):
    __tablename__ = "sedes"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(80), nullable=False, unique=True)
    direccion = db.Column(db.String(200), nullable=False)
    telefono = db.Column(db.String(20))
    hora_apertura = db.Column(db.Time, nullable=False)
    hora_cierre = db.Column(db.Time, nullable=False)
    activa = db.Column(db.Boolean, nullable=False, default=True)
    # Galería de fotos de portada (Cloudinary), de 0 a 5. Sin fotos, la carta usa el fondo de cerros.
    portadas = db.relationship(
        "SedePortada", order_by="SedePortada.orden", lazy="selectin", cascade="all, delete-orphan"
    )
    created_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=ahora_columna, onupdate=ahora_columna
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "nombre": self.nombre,
            "direccion": self.direccion,
            "telefono": self.telefono,
            "hora_apertura": self.hora_apertura.strftime("%H:%M") if self.hora_apertura else None,
            "hora_cierre": self.hora_cierre.strftime("%H:%M") if self.hora_cierre else None,
            "activa": self.activa,
            "portadas": [p.to_dict() for p in self.portadas],
            "portada_url": self.portadas[0].url if self.portadas else None,  # compatibilidad: la primera foto
        }

    def __repr__(self) -> str:
        return f"<Sede {self.nombre}>"
