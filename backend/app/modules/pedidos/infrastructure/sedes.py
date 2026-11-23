"""Adaptador de lectura del estado de la sede para Pedidos (HU-48 CA2)."""
from app.extensions import db
from app.models.sede import Sede


class SedeDePedidosSql:
    """Implementa `ConsultaSedePedidos` con una lectura por clave primaria."""

    def sede_activa(self, sede_id: int) -> bool | None:
        sede = db.session.get(Sede, sede_id)
        return None if sede is None else bool(sede.activa)
