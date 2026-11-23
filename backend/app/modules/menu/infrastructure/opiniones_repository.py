"""Persistencia SQLAlchemy de favoritos y calificaciones."""
from typing import Any

from sqlalchemy import delete, exists, select

from app.core.domain.tiempo import ahora_columna
from app.models.calificacion import Calificacion
from app.models.detalle_pedido import DetallePedido
from app.models.favorito import Favorito
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.models.producto import Producto
from app.models.producto_etiqueta import ProductoEtiqueta

from .upsert import con_reintento, upsert


def _compra_calificable(usuario_id: int):
    """Condición de RN-14 sobre `Pedido`: entregado, del usuario y con el pago no reembolsado."""
    return (
        Pedido.usuario_id == usuario_id,
        Pedido.estado == "ENTREGADO",
        Pedido.estado_pago != "REEMBOLSADO",
        ~exists().where(Pago.pedido_id == Pedido.id, Pago.estado == "REEMBOLSADO"),
    )


class SqlAlchemyOpiniones:
    def __init__(self, session: Any) -> None:
        self._session = session

    def producto(self, producto_id: int) -> dict[str, Any] | None:
        fila = self._session.execute(
            select(Producto.id, Producto.sede_id, Producto.nombre, Producto.activo).where(Producto.id == producto_id)
        ).first()
        return None if fila is None else dict(fila._mapping)

    # ---------------------------------------------------------------- favoritos
    def marcar_favorito(self, usuario_id: int, producto_id: int) -> None:
        # Idempotente: si ya estaba marcado (otro PUT, o uno simultáneo) no hace nada ni falla.
        con_reintento(self._session, lambda: upsert(
            self._session, Favorito, {"usuario_id": usuario_id, "producto_id": producto_id, "created_at": ahora_columna()},
            claves=["usuario_id", "producto_id"], actualizar=None))

    def quitar_favorito(self, usuario_id: int, producto_id: int) -> None:
        con_reintento(self._session, lambda: self._session.execute(
            delete(Favorito).where(Favorito.usuario_id == usuario_id, Favorito.producto_id == producto_id)))

    def favoritos_de(self, usuario_id: int, sede_id: int) -> list[dict[str, Any]]:
        productos = (
            self._session.query(Producto)
            .join(Favorito, Favorito.producto_id == Producto.id)
            .filter(Favorito.usuario_id == usuario_id, Producto.sede_id == sede_id, Producto.activo.is_(True))
            .order_by(Producto.nombre)
            .all()
        )
        ids = [p.id for p in productos]
        etiquetas = ProductoEtiqueta.mapa(ids)
        resumen = Calificacion.resumen(ids)
        return [
            {
                "id": p.id, "nombre": p.nombre, "descripcion": p.descripcion, "precio": float(p.precio),
                "imagen_url": p.imagen_url, "activo": p.activo, "agotado_manual": p.agotado_manual,
                "agotado_auto": p.agotado_auto, "disponible": p.disponible, "categoria_id": p.categoria_id,
                "etiquetas": etiquetas.get(p.id, []),
                "calificacion_promedio": resumen.get(p.id, (0.0, 0))[0],
                "calificacion_total": resumen.get(p.id, (0.0, 0))[1],
            }
            for p in productos
        ]

    # ------------------------------------------------------------ calificaciones
    def puede_calificar(self, usuario_id: int, producto_id: int) -> bool:
        return bool(
            self._session.execute(
                select(
                    exists().where(
                        DetallePedido.pedido_id == Pedido.id,
                        DetallePedido.producto_id == producto_id,
                        *_compra_calificable(usuario_id),
                    )
                )
            ).scalar()
        )

    def guardar_calificacion(self, usuario_id: int, producto_id: int, estrellas: int) -> None:
        """Upsert atómico sobre UNIQUE(usuario, producto): una sola fila y gana la última, aun con peticiones simultáneas."""
        ahora = ahora_columna()
        con_reintento(self._session, lambda: upsert(
            self._session, Calificacion,
            {"usuario_id": usuario_id, "producto_id": producto_id, "estrellas": estrellas, "created_at": ahora, "updated_at": ahora},
            claves=["usuario_id", "producto_id"], actualizar={"estrellas": estrellas, "updated_at": ahora}))

    def resumen(self, producto_id: int) -> tuple[float, int]:
        return Calificacion.resumen([producto_id]).get(producto_id, (0.0, 0))

    def mis_calificaciones(self, usuario_id: int, sede_id: int) -> dict[str, Any]:
        calificables = self._session.execute(
            select(DetallePedido.producto_id)
            .join(Pedido, Pedido.id == DetallePedido.pedido_id)
            .join(Producto, Producto.id == DetallePedido.producto_id)
            .where(Producto.sede_id == sede_id, *_compra_calificable(usuario_id))
            .distinct()
        ).scalars().all()
        mias = self._session.execute(
            select(Calificacion.producto_id, Calificacion.estrellas)
            .join(Producto, Producto.id == Calificacion.producto_id)
            .where(Calificacion.usuario_id == usuario_id, Producto.sede_id == sede_id)
        ).all()
        return {"calificables": sorted(calificables), "mias": {str(pid): est for pid, est in mias}}
