"""Reglas puras de etiquetas (HU-13) y plato recomendado del día (HU-14), sin Flask ni base de datos."""
from typing import Any

ETIQUETAS_PERMITIDAS = ("NUEVO", "PICANTE")


class ErrorDestacados(Exception):
    """Error de negocio con código estable y estado HTTP sugerido."""

    def __init__(self, mensaje: str, status_code: int, codigo: str) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.status_code = status_code
        self.codigo = codigo


def platillo_no_encontrado() -> ErrorDestacados:
    # 404 uniforme: también cuando el producto es de otra sede (no se revela que existe).
    return ErrorDestacados("Platillo no encontrado.", 404, "PLATILLO_NO_ENCONTRADO")


def etiquetas_invalidas(detalle: str) -> ErrorDestacados:
    return ErrorDestacados(detalle, 422, "ETIQUETA_NO_PERMITIDA")


def etiqueta_calculada() -> ErrorDestacados:
    return ErrorDestacados(
        "«Más vendido» se calcula automáticamente y no se puede asignar manualmente.",
        422,
        "ETIQUETA_CALCULADA",
    )


def producto_inactivo() -> ErrorDestacados:
    return ErrorDestacados("Solo se puede recomendar un producto activo.", 422, "PRODUCTO_INACTIVO")


def sede_requerida() -> ErrorDestacados:
    return ErrorDestacados("Indica la sede (sede_id).", 422, "SEDE_REQUERIDA")


def validar_etiquetas(valor: Any) -> tuple[str, ...]:
    """Lista de etiquetas permitidas, sin repetidas y en orden canónico. Vacía = quitar todas."""
    if not isinstance(valor, list):
        raise etiquetas_invalidas("«etiquetas» debe ser una lista.")
    if "MAS_VENDIDO" in valor:
        raise etiqueta_calculada()
    for item in valor:
        if not isinstance(item, str) or item not in ETIQUETAS_PERMITIDAS:
            raise etiquetas_invalidas(f"Etiqueta no permitida. Permitidas: {', '.join(ETIQUETAS_PERMITIDAS)}.")
    return tuple(e for e in ETIQUETAS_PERMITIDAS if e in valor)


# ------------------------------------------------------------------------------------ favoritos y calificaciones
def calificacion_no_permitida() -> ErrorDestacados:
    return ErrorDestacados(
        "Solo puedes calificar un plato que compraste y te entregaron.", 403, "CALIFICACION_NO_PERMITIDA"
    )


def estrellas_invalidas() -> ErrorDestacados:
    return ErrorDestacados("Las estrellas deben ser un entero de 1 a 5.", 422, "ESTRELLAS_INVALIDAS")


def validar_estrellas(valor: Any) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or not 1 <= valor <= 5:
        raise estrellas_invalidas()
    return valor
