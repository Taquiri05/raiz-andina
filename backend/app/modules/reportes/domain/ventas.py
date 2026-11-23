"""Reglas puras de ventas para HU-49 y HU-50.

Una venta financiera es un pago confirmado, no reembolsado ni marcado para
devolución, cuyo pedido no está cancelado. Los montos se atribuyen a cada pago
en su confirmación; las cantidades y productos se atribuyen una vez al pedido,
en la fecha de su primer pago válido.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable


MAX_DIAS_RANGO = 366
LIMITE_PRODUCTOS_PANTALLA = 10
CENTAVOS = Decimal("0.01")
ORDENES_PRODUCTOS = ("monto", "unidades")
MODALIDADES = ("DELIVERY", "RECOJO", "EN_MESA")


class ErrorRangoVentas(ValueError):
    def __init__(self, mensaje: str, codigo: str) -> None:
        self.mensaje = mensaje
        self.codigo = codigo
        super().__init__(mensaje)


@dataclass(frozen=True, slots=True)
class RangoVentas:
    desde: date
    hasta: date

    @property
    def inicio(self) -> datetime:
        return datetime.combine(self.desde, datetime.min.time())

    @property
    def fin_exclusivo(self) -> datetime:
        return datetime.combine(self.hasta + timedelta(days=1), datetime.min.time())


def rango_ventas(desde_texto: str | None, hasta_texto: str | None, hoy: date) -> RangoVentas:
    """Valida el rango inclusivo de la API; sin parámetros usa los últimos 30 días."""
    if desde_texto is None and hasta_texto is None:
        return RangoVentas(hoy - timedelta(days=29), hoy)
    if not desde_texto or not hasta_texto:
        raise ErrorRangoVentas("Debe indicar desde y hasta juntos.", "RANGO_INCOMPLETO")
    try:
        desde, hasta = date.fromisoformat(desde_texto), date.fromisoformat(hasta_texto)
    except ValueError as error:
        raise ErrorRangoVentas("Las fechas deben tener formato AAAA-MM-DD.", "FECHA_INVALIDA") from error
    if desde > hasta:
        raise ErrorRangoVentas("La fecha desde no puede ser posterior a hasta.", "RANGO_INVERTIDO")
    if (hasta - desde).days + 1 > MAX_DIAS_RANGO:
        raise ErrorRangoVentas(
            f"El rango máximo es de {MAX_DIAS_RANGO} días.", "RANGO_MAXIMO_EXCEDIDO"
        )
    return RangoVentas(desde, hasta)


@dataclass(frozen=True, slots=True)
class FilaConsultaVentas:
    """Fila plana de la única consulta fuente; puede repetirse por detalle."""

    pedido_id: int
    pedido_estado: str
    pedido_estado_cambiado_at: datetime
    sede_id: int
    sede_nombre: str
    sede_activa: bool
    pago_id: int | None
    pago_estado: str | None
    pago_metodo: str | None
    pago_monto: Decimal | None
    pago_confirmado_at: datetime | None
    pago_reembolsado_at: datetime | None
    pago_por_devolver_alertado_at: datetime | None
    detalle_id: int | None
    producto_id: int | None
    producto_nombre: str | None
    producto_cantidad: int | None
    producto_precio_unitario: Decimal | None
    pedido_modalidad: str | None = None


@dataclass(frozen=True, slots=True)
class PagoFuente:
    id: int
    pedido_id: int
    sede_id: int
    sede_nombre: str
    sede_activa: bool
    pedido_estado: str
    estado: str
    metodo: str
    monto: Decimal
    confirmado_at: datetime | None
    reembolsado_at: datetime | None
    por_devolver_alertado_at: datetime | None
    modalidad: str = ""


def _dinero(valor: Decimal | int | str | None) -> Decimal:
    return Decimal(str(valor or 0)).quantize(CENTAVOS, rounding=ROUND_HALF_UP)


def _formatear_dinero(valor: Decimal) -> str:
    return f"{_dinero(valor):.2f}"


def _porcentaje(parte: Decimal | int, total: Decimal | int) -> float:
    """Participación en % con un decimal; 0.0 cuando el total es cero."""
    if not total:
        return 0.0
    return float((Decimal(str(parte)) * 100 / Decimal(str(total))).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def periodo_anterior(rango: "RangoVentas") -> "RangoVentas":
    """Periodo inmediatamente anterior y de igual duración (en días inclusivos)."""
    dias = (rango.hasta - rango.desde).days + 1
    return RangoVentas(rango.desde - timedelta(days=dias), rango.desde - timedelta(days=1))


def _variacion(actual: Decimal | int, anterior: Decimal | int) -> dict:
    """Variación porcentual contra el periodo anterior; sin base (anterior = 0) no hay porcentaje."""
    actual_d, anterior_d = Decimal(str(actual)), Decimal(str(anterior))
    if anterior_d == 0:
        return {"variacion_pct": None, "direccion": None}
    pct = ((actual_d - anterior_d) * 100 / anterior_d).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    direccion = "sube" if actual_d > anterior_d else "baja" if actual_d < anterior_d else "igual"
    return {"variacion_pct": float(pct), "direccion": direccion}


def comparar_periodos(actual: dict, previo: dict, rango_previo: "RangoVentas") -> dict:
    """Compara los resúmenes de dos periodos de igual duración (tarjetas del dashboard)."""
    a, p = actual["resumen"], previo["resumen"]
    pares = {
        "ventas_netas": (Decimal(a["ventas_netas"]), Decimal(p["ventas_netas"])),
        "cantidad_ventas": (a["cantidad_ventas"], p["cantidad_ventas"]),
        "ticket_promedio": (Decimal(a["ticket_promedio"]), Decimal(p["ticket_promedio"])),
        "reembolsos": (Decimal(a["reembolsos"]["monto"]), Decimal(p["reembolsos"]["monto"])),
        "cancelados": (a["cancelados"]["cantidad"], p["cancelados"]["cantidad"]),
    }
    resultado = {
        "periodo_anterior": {"desde": rango_previo.desde.isoformat(), "hasta": rango_previo.hasta.isoformat()},
    }
    for clave, (valor_actual, valor_previo) in pares.items():
        monetario = isinstance(valor_actual, Decimal)
        resultado[clave] = {
            "actual": _formatear_dinero(valor_actual) if monetario else valor_actual,
            "anterior": _formatear_dinero(valor_previo) if monetario else valor_previo,
            **_variacion(valor_actual, valor_previo),
        }
    return resultado


def es_pago_venta(pago: PagoFuente) -> bool:
    """D1: regla explícita, independiente de la proyección estado_pago del pedido."""
    return (
        pago.estado == "CONFIRMADO"
        and pago.confirmado_at is not None
        and pago.reembolsado_at is None
        and pago.por_devolver_alertado_at is None
        and pago.pedido_estado != "CANCELADO"
    )


def _en_rango(instante: datetime | None, rango: RangoVentas) -> bool:
    return instante is not None and rango.inicio <= instante < rango.fin_exclusivo


def _filas_unicas(filas: Iterable[FilaConsultaVentas]):
    pagos: dict[int, PagoFuente] = {}
    pedidos: dict[int, FilaConsultaVentas] = {}
    detalles: dict[tuple[int, int], FilaConsultaVentas] = {}
    for fila in filas:
        pedidos.setdefault(fila.pedido_id, fila)
        if fila.pago_id is not None:
            pagos.setdefault(
                fila.pago_id,
                PagoFuente(
                    id=fila.pago_id,
                    pedido_id=fila.pedido_id,
                    sede_id=fila.sede_id,
                    sede_nombre=fila.sede_nombre,
                    sede_activa=bool(fila.sede_activa),
                    pedido_estado=fila.pedido_estado,
                    estado=fila.pago_estado or "",
                    metodo=fila.pago_metodo or "",
                    monto=_dinero(fila.pago_monto),
                    confirmado_at=fila.pago_confirmado_at,
                    reembolsado_at=fila.pago_reembolsado_at,
                    por_devolver_alertado_at=fila.pago_por_devolver_alertado_at,
                    modalidad=fila.pedido_modalidad or "",
                ),
            )
        if fila.detalle_id is not None:
            detalles.setdefault((fila.pedido_id, fila.detalle_id), fila)
    return pagos, pedidos, detalles


def resumir_ventas(
    filas: Iterable[FilaConsultaVentas],
    rango: RangoVentas,
    limite_productos: int | None = LIMITE_PRODUCTOS_PANTALLA,
    agrupar_productos_por_nombre: bool = False,
    orden_productos: str = "monto",
    incluir_productos: bool = True,
) -> dict:
    """Agrega en Python un único conjunto de filas, sin N+1 ni dinero float."""
    pagos, pedidos, detalles = _filas_unicas(filas)
    validos = sorted(
        (pago for pago in pagos.values() if es_pago_venta(pago)),
        key=lambda pago: (pago.confirmado_at, pago.id),
    )
    primeros: dict[int, PagoFuente] = {}
    for pago in validos:
        primeros.setdefault(pago.pedido_id, pago)

    pagos_rango = [pago for pago in validos if _en_rango(pago.confirmado_at, rango)]
    primeros_rango = {
        pedido_id: pago
        for pedido_id, pago in primeros.items()
        if _en_rango(pago.confirmado_at, rango)
    }

    por_dia = {
        (rango.desde + timedelta(days=indice)).isoformat(): {"cantidad": 0, "monto": Decimal("0")}
        for indice in range((rango.hasta - rango.desde).days + 1)
    }
    por_metodo: dict[str, dict] = {}
    por_sede: dict[int, dict] = {}
    por_hora = {hora: {"cantidad": 0, "monto": Decimal("0")} for hora in range(24)}
    por_modalidad: dict[str, dict] = {m: {"cantidad": 0, "monto": Decimal("0")} for m in MODALIDADES}
    for pago in pagos_rango:
        fecha = pago.confirmado_at.date().isoformat()
        por_dia[fecha]["monto"] += pago.monto
        metodo = por_metodo.setdefault(pago.metodo, {"metodo": pago.metodo, "cantidad": 0, "monto": Decimal("0")})
        metodo["monto"] += pago.monto
        sede = por_sede.setdefault(
            pago.sede_id,
            {
                "sede_id": pago.sede_id,
                "nombre": pago.sede_nombre,
                "activa": pago.sede_activa,
                "cantidad": 0,
                "monto": Decimal("0"),
            },
        )
        sede["monto"] += pago.monto
        por_hora[pago.confirmado_at.hour]["monto"] += pago.monto
        por_modalidad.setdefault(pago.modalidad, {"cantidad": 0, "monto": Decimal("0")})["monto"] += pago.monto

    for pago in primeros_rango.values():
        fecha = pago.confirmado_at.date().isoformat()
        por_hora[pago.confirmado_at.hour]["cantidad"] += 1
        por_modalidad[pago.modalidad]["cantidad"] += 1
        por_dia[fecha]["cantidad"] += 1
        por_metodo[pago.metodo]["cantidad"] += 1
        por_sede[pago.sede_id]["cantidad"] += 1

    productos: dict[tuple[int, str] | str, dict] = {}
    for pedido_id in (primeros_rango if incluir_productos else ()):
        for (detalle_pedido_id, _detalle_id), fila in detalles.items():
            if detalle_pedido_id != pedido_id:
                continue
            nombre = fila.producto_nombre or "Producto sin nombre"
            # El consolidado no representa una carta concreta: productos de sedes
            # distintas que comparten nombre se muestran como una sola fila.
            # En el alcance de una sede se conserva la identidad del producto.
            clave: tuple[int, str] | str = (
                nombre if agrupar_productos_por_nombre else (fila.producto_id or 0, nombre)
            )
            producto = productos.setdefault(
                clave,
                {
                    "producto_id": None if agrupar_productos_por_nombre else fila.producto_id,
                    "nombre": nombre,
                    "unidades": 0,
                    "subtotal": Decimal("0"),
                },
            )
            cantidad = int(fila.producto_cantidad or 0)
            producto["unidades"] += cantidad
            producto["subtotal"] += _dinero(fila.producto_precio_unitario) * cantidad

    reembolsos = [
        pago
        for pago in pagos.values()
        if pago.estado == "REEMBOLSADO" and _en_rango(pago.reembolsado_at, rango)
    ]
    cancelados = {
        pedido_id
        for pedido_id, fila in pedidos.items()
        if fila.pedido_estado == "CANCELADO" and _en_rango(fila.pedido_estado_cambiado_at, rango)
    }
    ventas_netas = sum((pago.monto for pago in pagos_rango), Decimal("0"))
    cantidad_ventas = len(primeros_rango)
    ticket_promedio = ventas_netas / cantidad_ventas if cantidad_ventas else Decimal("0")
    if orden_productos == "unidades":
        def clave_orden(producto):
            return (-producto["unidades"], -producto["subtotal"], producto["nombre"], producto["producto_id"] or 0)
    else:
        def clave_orden(producto):
            return (-producto["subtotal"], producto["nombre"], producto["producto_id"] or 0)
    productos_ordenados = sorted(productos.values(), key=clave_orden)
    # El % de las ventas se calcula sobre todos los productos del rango, no solo sobre el top mostrado.
    total_productos = sum((producto["subtotal"] for producto in productos_ordenados), Decimal("0"))
    if limite_productos is not None:
        productos_ordenados = productos_ordenados[:limite_productos]

    return {
        "resumen": {
            "ventas_netas": _formatear_dinero(ventas_netas),
            "cantidad_ventas": cantidad_ventas,
            "ticket_promedio": _formatear_dinero(ticket_promedio),
            "reembolsos": {
                "cantidad": len(reembolsos),
                "monto": _formatear_dinero(sum((pago.monto for pago in reembolsos), Decimal("0"))),
            },
            "cancelados": {"cantidad": len(cancelados)},
        },
        "por_dia": [
            {"fecha": fecha, "cantidad": valores["cantidad"], "monto": _formatear_dinero(valores["monto"])}
            for fecha, valores in por_dia.items()
        ],
        "por_metodo": [
            {
                "metodo": valores["metodo"],
                "cantidad": valores["cantidad"],
                "monto": _formatear_dinero(valores["monto"]),
                "porcentaje": _porcentaje(valores["monto"], ventas_netas),
            }
            for _metodo, valores in sorted(por_metodo.items())
        ],
        "por_hora": [
            {
                "hora": hora,
                "cantidad": valores["cantidad"],
                "monto": _formatear_dinero(valores["monto"]),
                "porcentaje": _porcentaje(valores["monto"], ventas_netas),
            }
            for hora, valores in por_hora.items()
        ],
        "por_modalidad": [
            {
                "modalidad": modalidad or "OTRO",
                "cantidad": valores["cantidad"],
                "monto": _formatear_dinero(valores["monto"]),
                "porcentaje": _porcentaje(valores["monto"], ventas_netas),
            }
            for modalidad, valores in por_modalidad.items()
        ],
        "por_producto": [
            {
                "producto_id": producto["producto_id"],
                "nombre": producto["nombre"],
                "unidades": producto["unidades"],
                "subtotal": _formatear_dinero(producto["subtotal"]),
                "porcentaje": _porcentaje(producto["subtotal"], total_productos),
            }
            for producto in productos_ordenados
        ],
        "por_sede": [
            {
                "sede_id": valores["sede_id"],
                "nombre": valores["nombre"],
                "activa": valores["activa"],
                "cantidad": valores["cantidad"],
                "monto": _formatear_dinero(valores["monto"]),
                "ticket_promedio": _formatear_dinero(
                    valores["monto"] / valores["cantidad"] if valores["cantidad"] else Decimal("0")
                ),
                "porcentaje": _porcentaje(valores["monto"], ventas_netas),
            }
            for _sede_id, valores in sorted(por_sede.items(), key=lambda item: (item[1]["nombre"], item[0]))
        ],
    }


def productos_mas_vendidos_por_unidades(
    filas: Iterable[FilaConsultaVentas], rango: RangoVentas
) -> list[dict]:
    """Proyección D1 de productos ordenada por unidades, no por subtotal."""
    datos = resumir_ventas(filas, rango, limite_productos=None)
    return sorted(
        (fila for fila in datos["por_producto"] if fila["producto_id"] is not None),
        key=lambda fila: (-fila["unidades"], fila["producto_id"]),
    )
