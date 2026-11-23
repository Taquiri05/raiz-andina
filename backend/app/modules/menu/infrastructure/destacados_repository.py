"""Persistencia SQLAlchemy de etiquetas y plato recomendado del día."""
from datetime import date
from typing import Any

from sqlalchemy import delete, select

from app.models.calificacion import Calificacion
from app.models.producto import Producto
from app.models.producto_etiqueta import ProductoEtiqueta
from app.models.recomendacion_dia import RecomendacionDia

from .upsert import con_reintento, upsert


class SqlAlchemyDestacados:
    def __init__(self, session: Any) -> None:
        self._session = session

    def producto(self, producto_id: int) -> dict[str, Any] | None:
        fila = self._session.execute(
            select(Producto.id, Producto.sede_id, Producto.nombre, Producto.activo).where(Producto.id == producto_id)
        ).first()
        return None if fila is None else dict(fila._mapping)

    def etiquetas_de(self, producto_id: int) -> list[str]:
        return ProductoEtiqueta.mapa([producto_id]).get(producto_id, [])

    def reemplazar_etiquetas(self, producto_id: int, etiquetas: tuple[str, ...]) -> None:
        def aplicar() -> None:
            actuales = set(self.etiquetas_de(producto_id))
            sobran = actuales - set(etiquetas)
            if sobran:
                self._session.execute(
                    delete(ProductoEtiqueta).where(
                        ProductoEtiqueta.producto_id == producto_id, ProductoEtiqueta.etiqueta.in_(sobran)
                    )
                )
            for etiqueta in sorted(set(etiquetas) - actuales):  # idempotente ante una petición simultánea
                upsert(self._session, ProductoEtiqueta, {"producto_id": producto_id, "etiqueta": etiqueta},
                       claves=["producto_id", "etiqueta"], actualizar=None)

        con_reintento(self._session, aplicar)

    def recomendacion(self, sede_id: int, fecha: date) -> dict[str, Any] | None:
        fila = self._session.execute(
            select(RecomendacionDia.id, RecomendacionDia.producto_id).where(
                RecomendacionDia.sede_id == sede_id, RecomendacionDia.fecha == fecha
            )
        ).first()
        return None if fila is None else dict(fila._mapping)

    def guardar_recomendacion(self, sede_id: int, producto_id: int, fecha: date) -> int:
        """Upsert sobre UNIQUE(sede, fecha): UPDATE y, si no había fila, INSERT; si otra petición insertó entre medias,
        el INSERT choca con la clave única y se repite el UPDATE (gana el último; nunca dos filas ni un 500)."""
        con_reintento(self._session, lambda: upsert(
            self._session, RecomendacionDia, {"sede_id": sede_id, "producto_id": producto_id, "fecha": fecha},
            claves=["sede_id", "fecha"], actualizar={"producto_id": producto_id}))
        return self._session.execute(
            select(RecomendacionDia.id).where(RecomendacionDia.sede_id == sede_id, RecomendacionDia.fecha == fecha)
        ).scalar_one()

    def quitar_recomendacion(self, sede_id: int, fecha: date) -> bool:
        borradas = self._session.execute(
            delete(RecomendacionDia).where(RecomendacionDia.sede_id == sede_id, RecomendacionDia.fecha == fecha)
        ).rowcount
        self._session.commit()
        return bool(borradas)

    def platillo_publico(self, producto_id: int) -> dict[str, Any] | None:
        p = self._session.get(Producto, producto_id)
        if p is None:
            return None
        return {
            "id": p.id, "nombre": p.nombre, "descripcion": p.descripcion, "precio": float(p.precio),
            "imagen_url": p.imagen_url, "activo": p.activo, "agotado_manual": p.agotado_manual,
            "agotado_auto": p.agotado_auto, "disponible": p.disponible, "categoria_id": p.categoria_id,
            "etiquetas": [
                etiqueta for etiqueta in ProductoEtiqueta.mapa([p.id]).get(p.id, [])
                if etiqueta != "MAS_VENDIDO"
            ],
            "calificacion_promedio": Calificacion.resumen([p.id]).get(p.id, (0.0, 0))[0],
            "calificacion_total": Calificacion.resumen([p.id]).get(p.id, (0.0, 0))[1],
        }
