"""Constancia interna de pago (HU-29, RF-PAG-05): reglas puras, sin Flask ni base de datos.

No es un comprobante electrónico SUNAT: es una constancia de Raíz Andina para el cliente.
"""
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.core.domain import InvariantViolation
from app.core.domain.tiempo import a_columna, formatear_fecha_hora_12h

LEYENDA_CONSTANCIA = (
    "Constancia interna de pago de Raíz Andina. "
    "No es un comprobante de pago electrónico SUNAT (boleta o factura)."
)
LEYENDA_REEMBOLSADO = "REEMBOLSADO"
LEYENDA_PENDIENTE_DEVOLUCION = "Pedido cancelado, pago pendiente de devolución"
ESTADOS_COMPROBABLES = ("CONFIRMADO", "REEMBOLSADO")
LARGO_MAXIMO_NUMERO = 20  # columna pagos.comprobante_numero VARCHAR(20)
MAXIMO_ID_PAGO = 99_999_999

_METODOS = {"TARJETA": "Tarjeta", "YAPE": "Yape", "PAGOEFECTIVO": "PagoEfectivo", "EFECTIVO": "Efectivo"}
_MODALIDADES = {"DELIVERY": "Delivery", "RECOJO": "Recojo en tienda", "EN_MESA": "En mesa"}
_CENTAVO = Decimal("0.01")


class ErrorComprobante(Exception):
    """El comprobante no existe o no puede verse. Un solo mensaje: no revela si el pedido existe."""

    def __init__(self, mensaje: str = "Comprobante no disponible para este pedido.", status_code: int = 404):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.status_code = status_code
        self.codigo = "COMPROBANTE_NO_DISPONIBLE"


def numero_comprobante(pago_id: int, confirmado_at: datetime) -> str:
    """RA-AAAA-NNNNNNNN: año de la confirmación (hora de Lima) y id del pago a 8 dígitos.

    Es determinista: dos asignaciones simultáneas para el mismo pago producen el mismo valor.
    """
    if not isinstance(pago_id, int) or isinstance(pago_id, bool) or not 0 < pago_id <= MAXIMO_ID_PAGO:
        raise InvariantViolation("El id del pago no cabe en el número de comprobante.")
    if confirmado_at is None:
        raise InvariantViolation("No hay fecha de confirmación para numerar el comprobante.")
    anio = a_columna(confirmado_at).year
    numero = f"RA-{anio:04d}-{pago_id:08d}"
    assert len(numero) <= LARGO_MAXIMO_NUMERO
    return numero


def _dinero(valor: Any) -> Decimal:
    return Decimal(str(valor)).quantize(_CENTAVO, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class LineaComprobante:
    producto: str
    cantidad: int
    precio_unitario: Decimal
    subtotal: Decimal

    def a_dict(self) -> dict[str, Any]:
        return {
            "producto": self.producto,
            "cantidad": self.cantidad,
            "precio_unitario": float(self.precio_unitario),
            "subtotal": float(self.subtotal),
        }


@dataclass(frozen=True)
class Comprobante:
    numero: str
    estado: str                      # CONFIRMADO | REEMBOLSADO
    fecha_pago: datetime
    fecha_reembolso: datetime | None
    pedido_codigo: str
    sede_nombre: str
    sede_direccion: str
    modalidad: str
    metodo_pago: str
    lineas: tuple[LineaComprobante, ...]
    subtotal: Decimal
    descuento: Decimal
    costo_delivery: Decimal
    total: Decimal
    leyenda: str = LEYENDA_CONSTANCIA
    pendiente_devolucion: bool = False  # V18: pago confirmado sobre un pedido cancelado, aún no devuelto

    @property
    def reembolsado(self) -> bool:
        return self.estado == "REEMBOLSADO"

    def a_dict(self) -> dict[str, Any]:
        return {
            "numero": self.numero,
            "estado": self.estado,
            "reembolsado": self.reembolsado,
            "etiqueta_reembolso": LEYENDA_REEMBOLSADO if self.reembolsado else None,
            "fecha_pago": self.fecha_pago.isoformat(),
            "fecha_reembolso": self.fecha_reembolso.isoformat() if self.fecha_reembolso else None,
            "pedido_codigo": self.pedido_codigo,
            "sede": {"nombre": self.sede_nombre, "direccion": self.sede_direccion},
            "modalidad": self.modalidad,
            "metodo_pago": self.metodo_pago,
            "lineas": [linea.a_dict() for linea in self.lineas],
            "subtotal": float(self.subtotal),
            "descuento": float(self.descuento),
            "costo_delivery": float(self.costo_delivery),
            "total": float(self.total),
            "leyenda": self.leyenda,
            "pendiente_devolucion": self.pendiente_devolucion,
            "leyenda_devolucion": LEYENDA_PENDIENTE_DEVOLUCION if self.pendiente_devolucion else None,
        }

    def nombre_archivo(self) -> str:
        return f"comprobante-{self.numero}.pdf"


def construir_comprobante(datos: dict[str, Any]) -> Comprobante:
    """Arma el comprobante con precios congelados del pedido (RN-04). Solo pagos CONFIRMADO o REEMBOLSADO."""
    if datos["estado"] not in ESTADOS_COMPROBABLES or not datos.get("numero"):
        raise ErrorComprobante()
    lineas = tuple(
        LineaComprobante(
            producto=item["nombre_producto"],
            cantidad=int(item["cantidad"]),
            precio_unitario=_dinero(item["precio_unitario"]),
            subtotal=_dinero(_dinero(item["precio_unitario"]) * int(item["cantidad"])),
        )
        for item in datos["lineas"]
    )
    return Comprobante(
        numero=datos["numero"],
        estado=datos["estado"],
        fecha_pago=datos["fecha_pago"],
        fecha_reembolso=datos.get("fecha_reembolso") if datos["estado"] == "REEMBOLSADO" else None,
        pedido_codigo=datos["pedido_codigo"],
        sede_nombre=datos["sede_nombre"],
        sede_direccion=datos["sede_direccion"],
        modalidad=_MODALIDADES.get(datos["modalidad"], datos["modalidad"]),
        metodo_pago=_METODOS.get(datos["metodo"], datos["metodo"]),
        lineas=lineas,
        subtotal=_dinero(datos["subtotal"]),
        descuento=_dinero(datos["descuento"]),
        costo_delivery=_dinero(datos["costo_delivery"]),
        total=_dinero(datos["total"]),
        pendiente_devolucion=datos["estado"] == "CONFIRMADO" and datos.get("pedido_estado") == "CANCELADO",
    )


def mensaje_correo(comprobante: Comprobante) -> tuple[str, str]:
    """Asunto y cuerpo (texto plano, en español) del correo con el comprobante adjunto."""
    asunto = f"Tu comprobante de pago {comprobante.numero} - Raíz Andina"
    cuerpo = (
        "Hola,\n\n"
        f"Gracias por tu compra en Raíz Andina ({comprobante.sede_nombre}). "
        f"Adjuntamos tu constancia de pago N.º {comprobante.numero} "
        f"por un total de S/ {comprobante.total:.2f} (pedido {comprobante.pedido_codigo}), "
        f"pagado el {formatear_fecha_hora_12h(comprobante.fecha_pago)}.\n\n"
        f"{comprobante.leyenda}\n\n"
        "Raíz Andina\n"
    )
    return asunto, cuerpo


def mensaje_reembolso(comprobante: Comprobante) -> tuple[str, str]:
    """Asunto y cuerpo (texto plano) del correo que confirma el reembolso al cliente (RF-PAG-06)."""
    asunto = f"Reembolso de tu pedido {comprobante.pedido_codigo} - Raíz Andina"
    fecha = (
        f" el {formatear_fecha_hora_12h(comprobante.fecha_reembolso)}" if comprobante.fecha_reembolso else ""
    )
    cuerpo = (
        "Hola,\n\n"
        f"Te confirmamos el reembolso de S/ {comprobante.total:.2f} del pedido {comprobante.pedido_codigo} "
        f"({comprobante.sede_nombre}), registrado{fecha}. "
        f"La constancia de pago N.º {comprobante.numero} queda marcada como {LEYENDA_REEMBOLSADO}.\n\n"
        "El dinero vuelve al medio de pago con el que pagaste. El tiempo en que lo ves reflejado "
        "depende de tu banco o billetera.\n\n"
        "Raíz Andina\n"
    )
    return asunto, cuerpo


def texto_seguro_latin1(texto: str) -> str:
    """Las fuentes base del PDF solo imprimen Latin-1 (tildes y ñ sí): lo demás se reemplaza."""
    sustituciones = {"–": "-", "—": "-", "“": '"', "”": '"', "‘": "'", "’": "'", "…": "...", "·": "-"}
    texto = "".join(sustituciones.get(c, c) for c in texto)
    return texto.encode("latin-1", errors="replace").decode("latin-1")
