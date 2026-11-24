"""Modelo TokenRecuperacion — enlaces de un solo uso para restablecer contraseña (RF-AUT-07)."""
from datetime import datetime

from app.extensions import db
from app.core.domain.tiempo import ahora_columna


class TokenRecuperacion(db.Model):
    __tablename__ = "tokens_recuperacion"

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id", ondelete="RESTRICT"),
        nullable=False,
    )
    # SHA-256 (hex, 64 caracteres) del token enviado por correo. El token en
    # texto plano nunca se persiste (database.md §3.2).
    token_hash = db.Column(db.CHAR(64), nullable=False, unique=True)
    expira_at = db.Column(db.DateTime, nullable=False)
    usado_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)

    def __repr__(self) -> str:
        return f"<TokenRecuperacion usuario={self.usuario_id} usado={self.usado_at is not None}>"
