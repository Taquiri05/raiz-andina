"""Modelo Auditoria — registro de solo inserción de acciones de A3/A4 (RN-16, RF-ADM-05)."""
from datetime import datetime

from sqlalchemy.dialects import mysql

from app.extensions import db
from app.core.domain.tiempo import ahora_columna

ACCIONES_AUDITORIA = (
    "CREAR",
    "EDITAR",
    "ELIMINAR",
    "REEMBOLSAR",
    "CAMBIAR_ESTADO",
    "LOGIN",
    "EXPORTAR",
)

# BIGINT UNSIGNED en MySQL; en SQLite (tests) un BIGINT PK no autoincrementa,
# así que ahí se usa INTEGER.
_ID_AUDITORIA = db.BigInteger().with_variant(mysql.BIGINT(unsigned=True), "mysql").with_variant(
    db.Integer, "sqlite"
)


class Auditoria(db.Model):
    """
    Tabla de alto volumen, solo inserción: nunca se edita ni se borra
    (database.md §3.9). Sin soft-delete ni columnas de auditoría propia.
    """

    __tablename__ = "auditoria"
    __table_args__ = (db.Index("ix_auditoria_sede_created", "sede_id", "created_at"),)

    id = db.Column(_ID_AUDITORIA, primary_key=True, autoincrement=True)
    usuario_id = db.Column(
        db.Integer, db.ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False
    )
    sede_id = db.Column(db.Integer, db.ForeignKey("sedes.id", ondelete="RESTRICT"), nullable=True)
    accion = db.Column(db.Enum(*ACCIONES_AUDITORIA, name="accion_auditoria"), nullable=False)
    entidad = db.Column(db.String(50), nullable=False)
    entidad_id = db.Column(db.Integer().with_variant(mysql.INTEGER(unsigned=True), "mysql"), nullable=True)
    datos_antes = db.Column(db.JSON, nullable=True)
    datos_despues = db.Column(db.JSON, nullable=True)
    ip = db.Column(db.String(45), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=ahora_columna)

    usuario = db.relationship("Usuario", lazy="joined")
    sede = db.relationship("Sede", lazy="joined")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "usuario": (
                {"id": self.usuario.id, "nombre": self.usuario.nombre, "email": self.usuario.email}
                if self.usuario
                else {"id": self.usuario_id}
            ),
            "sede": (
                {"id": self.sede.id, "nombre": self.sede.nombre}
                if self.sede
                else None
            ),
            "accion": self.accion,
            "entidad": self.entidad,
            "entidad_id": self.entidad_id,
            "datos_antes": self.datos_antes,
            "datos_despues": self.datos_despues,
            "ip": self.ip,
            "created_at": self.created_at.isoformat(),
        }

    def __repr__(self) -> str:
        return f"<Auditoria {self.accion} {self.entidad}#{self.entidad_id} por usuario {self.usuario_id}>"
