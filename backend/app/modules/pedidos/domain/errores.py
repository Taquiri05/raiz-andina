"""Error de negocio común de Pedidos; la presentación lo traduce a HTTP."""


class ErrorPedidos(Exception):
    """Error de reglas de Pedidos con código HTTP y, si aplica, un código estable para el cliente."""

    def __init__(self, mensaje: str, status_code: int, codigo: str | None = None):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.status_code = status_code
        self.codigo = codigo
