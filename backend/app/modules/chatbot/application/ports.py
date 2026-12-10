from typing import Protocol


class Interprete(Protocol):
    def decidir(self, mensaje: str, contexto: dict) -> tuple[str | None, dict]: ...

    def redactar(self, hechos: dict) -> str | tuple[str, dict] | None: ...


class CatalogoPublico(Protocol):
    def sedes(self) -> list[dict]: ...
    def categorias(self, sede_id: int) -> list[dict]: ...
    def productos(self, sede_id: int) -> list[dict]: ...
    def disponibilidad(self, sede_id: int, parametros: dict) -> dict: ...
    def mas_vendido(self, sede_id: int) -> dict | None: ...
    def destacado(self, sede_id: int) -> dict: ...


class ProveedorNoDisponible(RuntimeError):
    def __init__(self, categoria="proveedor_no_disponible", *, estado_http=None,
                 codigo_proveedor=None, motivo_finalizacion=None):
        super().__init__(categoria)
        self.categoria = categoria
        self.estado_http = estado_http
        self.codigo_proveedor = codigo_proveedor
        self.motivo_finalizacion = motivo_finalizacion


class LimiteProveedor(ProveedorNoDisponible):
    pass


class SesionNoDisponible(RuntimeError):
    def __init__(self, operacion="desconocida", categoria="redis_error"):
        super().__init__(categoria)
        self.operacion = operacion
        self.categoria = categoria


class CuotaAgotada(RuntimeError):
    pass


class FuentePublicaNoDisponible(RuntimeError):
    def __init__(self, contrato: str):
        super().__init__(contrato)
        self.operacion = contrato
        self.categoria = "fuente_publica_indisponible"


class ConsultaPublicaInvalida(ValueError):
    pass
