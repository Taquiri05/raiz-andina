"""Modelo Parametro — valores configurables del sistema (globales o por sede)."""
from datetime import datetime

from app.extensions import db
from app.core.domain.tiempo import ahora_columna


class Parametro(db.Model):
    __tablename__ = "parametros"
    __table_args__ = (db.UniqueConstraint("sede_id", "clave", name="uq_parametro_sede_clave"),)

    id = db.Column(db.Integer, primary_key=True)
    sede_id = db.Column(
        db.Integer,
        db.ForeignKey("sedes.id", ondelete="RESTRICT"),
        nullable=True,
    )
    clave = db.Column(db.String(60), nullable=False)
    valor = db.Column(db.String(100), nullable=False)
    descripcion = db.Column(db.String(200))
    updated_at = db.Column(
        db.DateTime, nullable=False, default=ahora_columna, onupdate=ahora_columna
    )

    @classmethod
    def get_valor(cls, clave: str, default=None, sede_id: int = None):
        """Obtiene el valor de una clave. `NULL` en sede_id = valor global."""
        parametro = cls.query.filter_by(clave=clave, sede_id=sede_id).first()
        return parametro.valor if parametro else default

    @classmethod
    def get_all_dict(cls, sede_id: int = None) -> dict:
        """Retorna los parámetros (de la sede indicada o globales) como clave:valor."""
        return {
            p.clave: p.valor
            for p in cls.query.filter_by(sede_id=sede_id).all()
        }

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "sede_id": self.sede_id,
            "clave": self.clave,
            "valor": self.valor,
            "descripcion": self.descripcion,
        }

    def __repr__(self) -> str:
        return f"<Parametro {self.clave}={self.valor} sede={self.sede_id}>"
