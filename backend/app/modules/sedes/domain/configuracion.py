"""Reglas puras de configuración administrable por sede."""
from typing import Any


CLAVES_PERMITIDAS = frozenset(
    (
        "nombre_negocio",
        "horario_apertura",
        "horario_cierre",
        "contacto_telefono",
        "contacto_email",
        "max_personas_reserva",
        "bloqueo_reserva_horas",
        "cancelacion_min_horas",
        "moneda",
    )
)


class ErrorReglaSedes(Exception):
    """Error de una regla de Sedes independiente de HTTP."""

    def __init__(self, mensaje: str, status_code: int = 400, campo: str | None = None):
        self.mensaje = mensaje
        self.status_code = status_code
        self.campo = campo
        super().__init__(mensaje)


def normalizar_items_configuracion(datos: Any) -> list[dict[str, str]]:
    """Normaliza los formatos históricos de configuración sin cambiar su contrato."""
    if isinstance(datos, list):
        items = datos
    elif isinstance(datos, dict) and "clave" in datos:
        items = [datos]
    elif isinstance(datos, dict):
        items = [{"clave": clave, "valor": valor} for clave, valor in datos.items()]
    else:
        raise ErrorReglaSedes("Se requiere un cuerpo JSON válido.", 400)

    normalizados = []
    for item in items:
        if not isinstance(item, dict):
            raise ErrorReglaSedes("Se requiere un cuerpo JSON válido.", 400)
        clave = item.get("clave")
        if clave not in CLAVES_PERMITIDAS:
            raise ErrorReglaSedes(f"Clave de configuración no reconocida: {clave}", 400)
        normalizados.append({"clave": clave, "valor": str(item.get("valor", ""))})
    return normalizados


def normalizar_valor_parametro(valor: Any) -> str:
    """Valida el valor editable de un parámetro individual."""
    if isinstance(valor, bool) or not isinstance(valor, (str, int, float)):
        raise ErrorReglaSedes("El valor debe ser texto o número.", 400, campo="valor")
    valor_normalizado = str(valor).strip()
    if not valor_normalizado:
        raise ErrorReglaSedes("El valor no puede estar vacío.", 400, campo="valor")
    if len(valor_normalizado) > 100:
        raise ErrorReglaSedes("El valor no puede superar 100 caracteres.", 400, campo="valor")
    return valor_normalizado
