"""Modelo ProductoEtiqueta — etiquetas manuales de un producto (HU-13, RF-MEN-07)."""
from app.extensions import db

ETIQUETAS = ("MAS_VENDIDO", "NUEVO", "PICANTE")


class ProductoEtiqueta(db.Model):
    __tablename__ = "producto_etiquetas"
    __table_args__ = (db.Index("ix_producto_etiquetas_etiqueta", "etiqueta"),)

    producto_id = db.Column(
        db.Integer,
        db.ForeignKey("productos.id", ondelete="CASCADE", name="fk_producto_etiqueta_producto"),
        primary_key=True,
    )
    etiqueta = db.Column(db.Enum(*ETIQUETAS, name="etiqueta_producto"), primary_key=True)

    @staticmethod
    def mapa(producto_ids: list[int]) -> dict[int, list[str]]:
        """Etiquetas de varios productos en UNA consulta, en el orden canónico (sin N+1)."""
        if not producto_ids:
            return {}
        filas = ProductoEtiqueta.query.filter(ProductoEtiqueta.producto_id.in_(producto_ids)).all()
        resultado: dict[int, list[str]] = {}
        for fila in filas:
            resultado.setdefault(fila.producto_id, []).append(fila.etiqueta)
        return {pid: sorted(vals, key=ETIQUETAS.index) for pid, vals in resultado.items()}
