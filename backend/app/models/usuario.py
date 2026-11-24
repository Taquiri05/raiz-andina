"""Modelo Usuario — los 4 actores del sistema (CLIENTE, COCINA, ADMIN_SEDE, SUPER_ADMIN)."""
import bcrypt
from datetime import datetime

from sqlalchemy import text

from app.extensions import db
from app.core.domain.tiempo import ahora_columna


class Usuario(db.Model):
    __tablename__ = "usuarios"
    __table_args__ = (
        db.Index(
            "uq_cocina_activa_por_sede",
            text("(CASE WHEN rol = 'COCINA' AND activo = 1 THEN sede_id END)"),
            unique=True,
        ),
        db.CheckConstraint(
            "(rol IN ('COCINA', 'ADMIN_SEDE', 'MOZO') AND sede_id IS NOT NULL) "
            "OR (rol IN ('CLIENTE', 'SUPER_ADMIN') AND sede_id IS NULL)",
            name="ck_usuario_sede_por_rol",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), nullable=False, unique=True)
    telefono = db.Column(db.String(20))
    password_hash = db.Column(db.String(255), nullable=False)
    rol = db.Column(
        db.Enum("CLIENTE", "COCINA", "ADMIN_SEDE", "SUPER_ADMIN", "MOZO", name="rol_usuario"),
        nullable=False,
        default="CLIENTE",
    )
    sede_id = db.Column(
        db.Integer,
        db.ForeignKey("sedes.id", ondelete="RESTRICT"),
        nullable=True,
    )
    activo = db.Column(db.Boolean, nullable=False, default=True)
    ultimo_login_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=ahora_columna, onupdate=ahora_columna
    )

    def set_password(self, password: str) -> None:
        """Hashea la contraseña con bcrypt (12 rounds) y la almacena."""
        self.password_hash = bcrypt.hashpw(
            password.encode("utf-8"),
            bcrypt.gensalt(rounds=12),
        ).decode("utf-8")

    def check_password(self, password: str) -> bool:
        """Verifica la contraseña contra el hash almacenado."""
        return bcrypt.checkpw(
            password.encode("utf-8"),
            self.password_hash.encode("utf-8"),
        )

    def to_dict(self, include_created_at: bool = True) -> dict:
        data = {
            "id": self.id,
            "nombre": self.nombre,
            "email": self.email,
            "telefono": self.telefono,
            "rol": self.rol,
            "sede_id": self.sede_id,
            "activo": self.activo,
        }
        if include_created_at:
            data["created_at"] = self.created_at.isoformat()
        return data

    def __repr__(self) -> str:
        return f"<Usuario {self.email} [{self.rol}]>"
