"""Modelo WebhookEvento — registro de notificaciones recibidas de Mercado Pago."""
from datetime import datetime

from app.extensions import db
from app.core.domain.tiempo import ahora_columna


class WebhookEvento(db.Model):
    __tablename__ = "webhook_eventos"

    id = db.Column(db.Integer, primary_key=True)
    evento_id = db.Column(db.String(80), nullable=False, unique=True)
    tipo = db.Column(db.String(60), nullable=False)
    payload = db.Column(db.JSON, nullable=False)
    procesado = db.Column(db.Boolean, nullable=False, default=False)
    error = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "evento_id": self.evento_id,
            "tipo": self.tipo,
            "procesado": self.procesado,
            "error": self.error,
            "created_at": self.created_at.isoformat(),
        }

    def __repr__(self) -> str:
        return f"<WebhookEvento {self.evento_id} [{self.tipo}]>"
