"""Reglas puras del kardex: valorización por promedio ponderado, saldos, cobertura y reposición sugerida."""
from decimal import ROUND_HALF_UP, Decimal

DIAS_COBERTURA_MINIMA = 3
DIAS_REPOSICION = 7
MAX_DIAS_RANGO = 366
MIN_DIAS_HISTORIAL = 7
MIN_SALIDAS_VENTA = 3
MAX_COBERTURA_MOSTRADA = 90
POCOS_DATOS = "Pocos datos"
SIN_CONSUMO = "Sin consumo"
MAS_DE_90 = "Más de 90"

_CERO = Decimal("0")
_CUATRO = Decimal("0.0001")
_TRES = Decimal("0.001")


def redondear_costo(valor: Decimal) -> Decimal:
    return valor.quantize(_CUATRO, rounding=ROUND_HALF_UP)


def valorizar(movimientos: list[dict]) -> list[dict]:
    """Valoriza movimientos ya ordenados (cronológico) de UN insumo por promedio ponderado.

    Cada movimiento trae ``tipo``, ``cantidad`` (con signo), ``stock_resultante`` y ``costo_unitario`` (solo las
    entradas pueden traerlo). Una entrada con costo recalcula el promedio; todo lo demás (entradas sin costo, salidas,
    ajustes y reversiones) se valoriza al promedio vigente. Sin ningún costo registrado todo queda en ``None``.
    """
    promedio: Decimal | None = None
    resultado = []
    for mov in movimientos:
        cantidad = Decimal(mov["cantidad"])
        costo = mov.get("costo_unitario")
        if mov["tipo"] == "ENTRADA" and costo is not None and cantidad > 0:
            costo = Decimal(costo)
            previo = max(Decimal(mov["stock_resultante"]) - cantidad, _CERO)
            promedio = costo if promedio is None else redondear_costo((previo * promedio + cantidad * costo) / (previo + cantidad))
            aplicado = costo
        else:
            aplicado = promedio
        resultado.append({
            "costo_unitario": aplicado,
            "costo_total": (cantidad * aplicado).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if aplicado is not None else None,
            "costo_promedio": promedio,
            "saldo_valorizado": (Decimal(mov["stock_resultante"]) * promedio).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if promedio is not None else None,
        })
    return resultado


def saldo_inicial(stock_actual: Decimal, cantidades_desde_inicio: list[Decimal]) -> Decimal:
    """Saldo al comenzar el periodo: stock actual menos todo lo movido desde el inicio del periodo hasta hoy."""
    return Decimal(stock_actual) - sum((Decimal(c) for c in cantidades_desde_inicio), _CERO)


def totales_periodo(movimientos: list[dict]) -> dict:
    """Entradas, salidas por venta, ajustes (neto con signo) y reversiones del periodo, en la unidad del insumo."""
    totales = {"entradas": _CERO, "salidas": _CERO, "ajustes": _CERO, "reversiones": _CERO}
    for mov in movimientos:
        cantidad = Decimal(mov["cantidad"])
        if mov["tipo"] == "ENTRADA":
            totales["entradas"] += cantidad
        elif mov["tipo"] == "SALIDA_VENTA":
            totales["salidas"] += -cantidad
        elif mov["tipo"] == "AJUSTE":
            totales["ajustes"] += cantidad
        elif mov["tipo"] == "REVERSION":
            totales["reversiones"] += cantidad
    return totales


def consumo_diario(salidas: Decimal, dias: int) -> Decimal:
    return Decimal(salidas) / Decimal(max(dias, 1))


def dias_cobertura(stock: Decimal, consumo: Decimal) -> Decimal | None:
    """Días que alcanza el stock al ritmo del periodo; ``None`` si no hubo consumo."""
    return Decimal(stock) / Decimal(consumo) if Decimal(consumo) > 0 else None


def dias_con_historial(primer_movimiento, hasta) -> int:
    """Días desde el primer movimiento del insumo dentro del periodo hasta el fin del periodo (ambos incluidos), mínimo 1."""
    if primer_movimiento is None:
        return 1
    return max((hasta - primer_movimiento).days + 1, 1)


def datos_suficientes(dias_historial: int, salidas_venta: int, consumo: Decimal) -> bool:
    """Hay base para estimar la cobertura: al menos 7 días de historial, 3 salidas por venta y consumo real."""
    return dias_historial >= MIN_DIAS_HISTORIAL and salidas_venta >= MIN_SALIDAS_VENTA and Decimal(consumo) > 0


def cobertura_visible(stock: Decimal, consumo: Decimal, suficientes: bool) -> tuple[Decimal | None, str | None]:
    """(días, etiqueta): «Sin consumo», «Pocos datos» o «Más de 90» reemplazan al número; si no, etiqueta ``None``."""
    if Decimal(consumo) <= 0:
        return None, SIN_CONSUMO
    if not suficientes:
        return None, POCOS_DATOS
    dias = Decimal(stock) / Decimal(consumo)
    if dias > MAX_COBERTURA_MOSTRADA:
        return dias, MAS_DE_90
    return dias, None


def estado_stock(stock: Decimal, minimo: Decimal) -> str:
    if Decimal(stock) <= 0:
        return "Agotado"
    return "Bajo mínimo" if Decimal(stock) <= Decimal(minimo) else "OK"


def necesita_reposicion(stock: Decimal, minimo: Decimal, cobertura: Decimal | None, suficientes: bool = True) -> bool:
    """Bajo el mínimo, o con menos de 3 días de cobertura (esto último solo si hay datos suficientes)."""
    if Decimal(stock) <= Decimal(minimo):
        return True
    return suficientes and cobertura is not None and cobertura < DIAS_COBERTURA_MINIMA


def reposicion_sugerida(consumo: Decimal, stock_actual: Decimal, minimo: Decimal | None = None, suficientes: bool = True) -> Decimal:
    """Con datos suficientes: (consumo diario × 7) − stock actual. Sin ellos: (stock mínimo × 2) − stock actual. Nunca negativa."""
    objetivo = Decimal(consumo) * DIAS_REPOSICION if suficientes or minimo is None else Decimal(minimo) * 2
    return max(objetivo - Decimal(stock_actual), _CERO).quantize(_TRES, rounding=ROUND_HALF_UP)
