"""Modelo Categoria — categorías del menú digital, configurables por sede."""
from typing import Optional

from app.extensions import db


class Categoria(db.Model):
    __tablename__ = "categorias"

    __table_args__ = (db.UniqueConstraint("sede_id", "nombre", name="uq_categoria_sede_nombre"),)

    id = db.Column(db.Integer, primary_key=True)
    # Cada sede tiene sus categorías. NULL = categoría global heredada (tras la migración queda oculta y sin uso).
    sede_id = db.Column(db.Integer, db.ForeignKey("sedes.id", ondelete="RESTRICT"), nullable=True)
    nombre = db.Column(db.String(100), nullable=False)
    descripcion = db.Column(db.Text)
    orden = db.Column(db.SmallInteger, nullable=False, default=0)
    activo = db.Column(db.Boolean, nullable=False, default=True)

    # Relación inversa
    productos = db.relationship("Producto", backref="categoria", lazy="dynamic")

    def to_dict(
        self,
        include_platillos: bool = False,
        solo_activos: bool = True,
        sede_id: Optional[int] = None,
    ) -> dict:
        data = {
            "id": self.id,
            "sede_id": self.sede_id,
            "nombre": self.nombre,
            "descripcion": self.descripcion,
            "orden": self.orden,
            "activo": self.activo,
        }
        if include_platillos:
            from app.models.producto import Producto  # evita import circular
            from app.models.calificacion import Calificacion
            from app.models.producto_etiqueta import ProductoEtiqueta

            query = self.productos
            if sede_id is not None:
                query = query.filter_by(sede_id=sede_id)
            if solo_activos:
                query = query.filter_by(activo=True)
            productos = query.order_by(Producto.nombre).all()
            etiquetas = ProductoEtiqueta.mapa([p.id for p in productos])  # una sola consulta para toda la categoría
            resumen = Calificacion.resumen([p.id for p in productos])  # promedio y total con un GROUP BY (D6)
            data["platillos"] = [
                {
                    "id": p.id,
                    "nombre": p.nombre,
                    "descripcion": p.descripcion,
                    "precio": float(p.precio),
                    "imagen_url": p.imagen_url,
                    "activo": p.activo,
                    "agotado_manual": p.agotado_manual,
                    "agotado_auto": p.agotado_auto,
                    "disponible": p.disponible,
                    "etiquetas": etiquetas.get(p.id, []),
                    "calificacion_promedio": resumen.get(p.id, (0.0, 0))[0],
                    "calificacion_total": resumen.get(p.id, (0.0, 0))[1],
                }
                for p in productos
            ]
        return data

    def __repr__(self) -> str:
        return f"<Categoria {self.nombre}>"
