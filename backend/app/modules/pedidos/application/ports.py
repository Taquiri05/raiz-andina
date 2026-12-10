"""Puertos de salida para el módulo Pedidos."""
from typing import Any, Protocol


class PuertoCupones(Protocol):
    """Único acceso de Pedidos a Fidelización (database.md, "Crear pedido")."""

    def reservar(self, usuario_id: int, codigo: str, subtotal: Any) -> dict[str, Any]:
        """Valida el cupón y lo marca USADO dentro de la transacción del pedido.

        Devuelve {'cupon_id': int, 'descuento': Decimal}; lanza ServiceError si no aplica.
        """


class LecturaPedidoParaRepetir(Protocol):
    """Lectura del pedido original (HU-23). Solo lectura: no cambia nada."""

    def obtener_para_repetir(self, pedido_id: int, usuario_id: int) -> dict[str, Any] | None:
        """Devuelve el pedido del cliente, o None si no existe, es ajeno o es EN_MESA.

        Forma: {'sede': {'id', 'nombre', 'activa'}, 'detalles': [{'producto_id',
        'nombre_producto', 'cantidad', 'nota', 'precio_unitario'}]}.
        """


class ConsultaProductosMenu(Protocol):
    """Único acceso de Pedidos al catálogo vigente de Menú para repetir un pedido."""

    def consultar_productos(self, ids: list[int]) -> dict[int, dict[str, Any]]:
        """Una sola consulta para todos los ids; los que no existen no aparecen en el mapa.

        Cada valor: {'sede_id', 'nombre', 'precio', 'activo', 'agotado_manual', 'agotado_auto', 'imagen_url' (puede ser None)}.
        """


class ConsultaSedePedidos(Protocol):
    """Lectura mínima de la sede para decidir si se acepta un pedido."""

    def sede_activa(self, sede_id: int) -> bool | None:
        """True/False según `activa`; None si la sede no existe."""


class OperacionesPedidos(Protocol):
    """Contrato que implementa la infraestructura SQLAlchemy transitoria."""

    def crear_pedido_takeaway(self, datos: dict, usuario_id: int | None = None,
                             intento: str | None = None) -> dict: ...
    def recuperar_checkout(self, datos: dict, usuario_id: int | None, intento: str) -> dict | None: ...
    def crear_pedido(self, datos: dict, usuario_id: int | None = None, intento: str | None = None) -> dict: ...
    def actualizar_estado_pedido(self, pedido_id: int, nuevo_estado: str, sede_id: int | None = None, actor_id: int | None = None) -> dict: ...
    def cambiar_estado_pedido(self, pedido_id: int, nuevo_estado: str, sede_id: int | None = None, usuario_id: int | None = None, rol: str | None = None) -> dict: ...
    def cancelar_pedidos_pago_vencido(self) -> int: ...

    # Las consultas conservan el contrato histórico de filtros y serialización.
    def __getattr__(self, nombre: str) -> Any: ...
