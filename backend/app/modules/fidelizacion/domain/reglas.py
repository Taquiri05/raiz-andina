"""Reglas puras de Fidelización (RN-08, RN-09, RN-10, RF-FID)."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal
from typing import Any

from app.core.domain import DomainEvent

NIVELES = ("BRONCE", "PLATA", "ORO")
ETIQUETA_NIVEL = {"BRONCE": "Bronce", "PLATA": "Plata", "ORO": "Oro"}
ESTADOS_PEDIDO_ACREDITABLES = ("ENTREGADO",)


class ErrorFidelizacion(Exception):
    """Error de caso de uso traducible por la capa de presentación."""

    def __init__(self, mensaje: str, status_code: int, *, campo: str | None = None) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.status_code = status_code
        self.campo = campo


def _decimal(valor: Any, defecto: str) -> Decimal:
    try:
        resultado = Decimal(str(valor).strip().replace(",", "."))
    except Exception:
        return Decimal(defecto)
    return resultado if resultado > 0 else Decimal(defecto)


@dataclass(frozen=True, slots=True)
class Configuracion:
    """Parámetros del programa (RF-FID-05); salen de la tabla `parametros`."""

    puntos_por_sol: Decimal = Decimal("1")
    nivel_plata_min: int = 500
    nivel_oro_min: int = 1500
    multiplicador_plata: Decimal = Decimal("1.25")
    multiplicador_oro: Decimal = Decimal("1.5")

    @classmethod
    def desde_parametros(cls, parametros: dict[str, str]) -> "Configuracion":
        defecto = cls()
        plata = int(_decimal(parametros.get("nivel_plata_min"), str(defecto.nivel_plata_min)))
        oro = int(_decimal(parametros.get("nivel_oro_min"), str(defecto.nivel_oro_min)))
        if oro <= plata:  # umbrales incoherentes: se vuelve a los valores de fábrica
            plata, oro = defecto.nivel_plata_min, defecto.nivel_oro_min
        return cls(
            puntos_por_sol=_decimal(parametros.get("puntos_por_sol"), str(defecto.puntos_por_sol)),
            nivel_plata_min=plata,
            nivel_oro_min=oro,
            multiplicador_plata=_decimal(
                parametros.get("multiplicador_plata"), str(defecto.multiplicador_plata)
            ),
            multiplicador_oro=_decimal(
                parametros.get("multiplicador_oro"), str(defecto.multiplicador_oro)
            ),
        )


def nivel_para(puntos_12_meses: int, config: Configuracion) -> str:
    """RN-09: Bronce hasta el umbral de Plata; Plata hasta el de Oro; Oro desde allí."""
    if puntos_12_meses >= config.nivel_oro_min:
        return "ORO"
    if puntos_12_meses >= config.nivel_plata_min:
        return "PLATA"
    return "BRONCE"


def rango(nivel: str) -> int:
    return NIVELES.index(nivel)


def multiplicador_de(nivel: str, config: Configuracion) -> Decimal:
    return {
        "BRONCE": Decimal("1"),
        "PLATA": config.multiplicador_plata,
        "ORO": config.multiplicador_oro,
    }[nivel]


def puntos_a_acreditar(total: Decimal | float | str, nivel: str, config: Configuracion) -> int:
    """RN-08: puntos por S/ pagado × multiplicador del nivel vigente, hacia abajo a enteros."""
    base = Decimal(str(total)) * config.puntos_por_sol * multiplicador_de(nivel, config)
    return int(base.to_integral_value(rounding=ROUND_FLOOR))


def progreso_de_nivel(puntos_12_meses: int, nivel: str, config: Configuracion) -> dict[str, Any]:
    """Datos para la barra de progreso: siguiente nivel y puntos que faltan."""
    if nivel == "ORO":
        return {"siguiente_nivel": None, "puntos_faltantes": 0, "umbral_siguiente": None}
    siguiente = "PLATA" if nivel == "BRONCE" else "ORO"
    umbral = config.nivel_plata_min if siguiente == "PLATA" else config.nivel_oro_min
    return {
        "siguiente_nivel": siguiente,
        "puntos_faltantes": max(umbral - puntos_12_meses, 0),
        "umbral_siguiente": umbral,
    }


def validar_canje(*, saldo: int, nivel: str, item: dict[str, Any]) -> None:
    """HU-42 CA1: saldo suficiente, nivel mínimo y cupón activo del catálogo."""
    if not item["activo"]:
        raise ErrorFidelizacion("Ese cupón ya no está disponible en el catálogo.", 409, campo="catalogo_id")
    if rango(nivel) < rango(item["nivel_minimo"]):
        raise ErrorFidelizacion(
            f"Necesitas nivel {ETIQUETA_NIVEL[item['nivel_minimo']]} para canjear este cupón.",
            403,
            campo="catalogo_id",
        )
    if saldo < item["puntos_requeridos"]:
        raise ErrorFidelizacion(
            f"Te faltan {item['puntos_requeridos'] - saldo} puntos para canjear este cupón.",
            409,
            campo="catalogo_id",
        )


def vencimiento(ahora: datetime, vigencia_dias: int) -> datetime:
    return ahora + timedelta(days=vigencia_dias)


def validar_cupon(
    cupon: dict[str, Any] | None, *, usuario_id: int, subtotal: Decimal, ahora: datetime
) -> Decimal:
    """RN-10 y HU-42 CA3: devuelve el descuento o lanza un error claro.

    Un cupón de otro cliente se informa como inexistente, sin revelar que existe.
    """
    if cupon is None or cupon["usuario_id"] != usuario_id:
        raise ErrorFidelizacion("Cupón no encontrado.", 404, campo="cupon_codigo")
    if cupon["estado"] == "USADO":
        raise ErrorFidelizacion("Ese cupón ya fue usado.", 409, campo="cupon_codigo")
    if cupon["estado"] == "VENCIDO" or cupon["vence_at"] <= ahora:
        raise ErrorFidelizacion("Ese cupón está vencido.", 409, campo="cupon_codigo")
    minimo = Decimal(str(cupon["monto_minimo_pedido"]))
    if subtotal < minimo:
        raise ErrorFidelizacion(
            f"Este cupón requiere un pedido de al menos S/ {minimo:.2f}.", 422, campo="cupon_codigo"
        )
    return calcular_descuento(cupon["tipo_descuento"], Decimal(str(cupon["valor"])), subtotal)


def calcular_descuento(tipo: str, valor: Decimal, subtotal: Decimal) -> Decimal:
    """El descuento nunca supera el subtotal de los productos (el delivery no se descuenta)."""
    if tipo == "PORCENTAJE":
        bruto = subtotal * valor / Decimal("100")
    else:
        bruto = valor
    return min(bruto, subtotal).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def cupon_expirado(cupon: dict[str, Any], ahora: datetime) -> bool:
    return cupon["vence_at"] <= ahora


def evento_nivel_cambiado(usuario_id: int, anterior: str, nuevo: str) -> DomainEvent:
    """CA3: el cliente sube (o baja, en el recálculo diario) de nivel."""
    return DomainEvent(
        "nivel_cambiado",
        {"usuario_id": usuario_id, "nivel_anterior": anterior, "nivel": nuevo,
         "sube": rango(nuevo) > rango(anterior)},
    )


def evento_puntos_acreditados(usuario_id: int, puntos: int, saldo: int, pedido_id: int) -> DomainEvent:
    return DomainEvent(
        "puntos_acreditados",
        {"usuario_id": usuario_id, "puntos": puntos, "saldo": saldo, "pedido_id": pedido_id},
    )


CLAVES_NIVELES = (
    "puntos_por_sol", "nivel_plata_min", "nivel_oro_min", "multiplicador_plata", "multiplicador_oro",
)


def validar_niveles(datos: dict[str, Any]) -> dict[str, str]:
    """HU-43 CA2: umbrales y multiplicadores coherentes, listos para guardarse como parámetros."""
    desconocidas = set(datos) - set(CLAVES_NIVELES)
    if desconocidas:
        raise ErrorFidelizacion(f"Parámetro desconocido: {sorted(desconocidas)[0]}.", 400, campo=sorted(desconocidas)[0])
    actual = Configuracion()
    try:
        puntos_por_sol = Decimal(str(datos.get("puntos_por_sol", actual.puntos_por_sol)))
        plata = int(Decimal(str(datos.get("nivel_plata_min", actual.nivel_plata_min))))
        oro = int(Decimal(str(datos.get("nivel_oro_min", actual.nivel_oro_min))))
        mult_plata = Decimal(str(datos.get("multiplicador_plata", actual.multiplicador_plata)))
        mult_oro = Decimal(str(datos.get("multiplicador_oro", actual.multiplicador_oro)))
    except Exception as error:
        raise ErrorFidelizacion("Los valores deben ser numéricos.", 400) from error
    if puntos_por_sol <= 0:
        raise ErrorFidelizacion("Los puntos por sol deben ser mayores que cero.", 400, campo="puntos_por_sol")
    if plata < 1:
        raise ErrorFidelizacion("El umbral de Plata debe ser de al menos 1 punto.", 400, campo="nivel_plata_min")
    if oro <= plata:
        raise ErrorFidelizacion("El umbral de Oro debe ser mayor que el de Plata.", 400, campo="nivel_oro_min")
    if mult_plata < 1:
        raise ErrorFidelizacion("El multiplicador de Plata no puede ser menor que 1.", 400, campo="multiplicador_plata")
    if mult_oro < mult_plata:
        raise ErrorFidelizacion("El multiplicador de Oro no puede ser menor que el de Plata.", 400, campo="multiplicador_oro")
    completos = {
        "puntos_por_sol": puntos_por_sol, "nivel_plata_min": plata, "nivel_oro_min": oro,
        "multiplicador_plata": mult_plata, "multiplicador_oro": mult_oro,
    }
    return {clave: format(valor.normalize(), "f") if isinstance(valor, Decimal) else str(valor)
            for clave, valor in completos.items() if clave in datos}
