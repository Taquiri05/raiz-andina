"""Modelo SedePortada — galería de fotos de portada de una sede (máximo 5, ordenadas)."""
from app.core.domain.tiempo import ahora_columna
from app.extensions import db

MAXIMO_PORTADAS = 5


class SedePortada(db.Model):
    __tablename__ = "sede_portadas"

    id = db.Column(db.Integer, primary_key=True)
    sede_id = db.Column(db.Integer, db.ForeignKey("sedes.id", ondelete="CASCADE"), nullable=False, index=True)
    url = db.Column(db.String(500), nullable=False)
    public_id = db.Column(db.String(200), nullable=True)  # id en Cloudinary (nunca se expone ni se audita)
    orden = db.Column(db.SmallInteger, nullable=False, default=1)
    created_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)

    def to_dict(self) -> dict:
        return {"id": self.id, "url": self.url, "orden": self.orden}
