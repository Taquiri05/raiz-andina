"""Libro Excel del kardex de inventario (openpyxl). Recibe datos ya calculados; no consulta la base.

El aspecto (contenido centrado desde la columna B, banner de la marca, tamaños, encabezados, bordes, filas alternadas,
centrado, anchos e impresión) viene de `app.core.infrastructure.estilos_excel`, el mismo estilo del Excel de Reportes.
Los datos, columnas y cálculos no cambian: solo se desplazan una columna a la derecha (la A es el espaciador).
"""
from decimal import Decimal
from io import BytesIO

from openpyxl import Workbook

from app.core.domain.tiempo import formatear_hora_12h, a_columna
from app.core.infrastructure import estilos_excel as est

ETIQUETA_TIPO = {"ENTRADA": "Entrada", "SALIDA_VENTA": "Salida por venta", "AJUSTE": "Ajuste", "REVERSION": "Reversión"}
SIN_DATO = "—"
FORMATO_SOLES = est.FORMATOS["moneda"]
_ALERTA = est.relleno("FDE2C8")
_CRITICO = est.relleno("F8D0CB")
_NEGRITA = est.fuente(est.T_CUERPO, True)
_texto = est.texto_seguro  # Evita que un texto de usuario se ejecute como fórmula al abrir el libro.


def c(n: int) -> int:
    """Columna absoluta de la columna `n` (desde 1) de la tabla: la tabla empieza en la B."""
    return est.COL0 + n - 1


def fecha_hora_excel(valor) -> str:
    """«09/11/2026 9:05 p. m.» en hora de Lima."""
    local = a_columna(valor)
    return f"{local:%d/%m/%Y} {formatear_hora_12h(local)}"


def _fecha(valor) -> str:
    return f"{valor:%d/%m/%Y}"


def _formato_cantidad(unidad: str) -> str:
    return "#,##0" if unidad == "UNIDAD" else "#,##0.000"


def _num(valor):
    return None if valor is None else float(valor)


def _celda_cantidad(hoja, fila, columna, valor, unidad):
    celda = hoja.cell(fila, columna, _num(valor))
    celda.number_format = _formato_cantidad(unidad)
    return celda


def _celda_soles(hoja, fila, columna, valor):
    """Soles con S/ y 2 decimales; sin valor, «—» (no hay costos registrados)."""
    celda = hoja.cell(fila, columna, SIN_DATO if valor is None else float(valor))
    if valor is not None:
        celda.number_format = FORMATO_SOLES
    return celda


def _celda_cobertura(hoja, fila, columna, dias, etiqueta):
    """Días con un decimal, o el texto «Sin consumo» / «Pocos datos» / «Más de 90»."""
    celda = hoja.cell(fila, columna, etiqueta if etiqueta else float(dias))
    if not etiqueta:
        celda.number_format = "#,##0.0"
    return celda


def _cabecera(hoja, fila, titulos):
    for indice, titulo in enumerate(titulos, start=1):
        hoja.cell(fila, c(indice), titulo)
    est.estilizar_encabezado(hoja, fila, c(len(titulos)))


def _lineas(datos) -> list[str]:
    return [
        f"Sede: {_texto(datos['sede'])}",
        f"Periodo: {_fecha(datos['desde'])} al {_fecha(datos['hasta'])} ({datos['dias']} días)",
        f"Generado: {fecha_hora_excel(datos['generado'])}",
    ]


def _hoja_resumen(libro, datos):
    hoja = libro.active
    hoja.title = "Resumen"
    titulos = ["Categoría", "Insumo", "Unidad", "Stock inicial", "Entradas", "Salidas", "Ajustes", "Reversiones", "Stock final",
               "Stock mínimo", "Estado", "Consumo promedio diario", "Días de cobertura", "Costo promedio", "Valor del stock"]
    fila_cab = est.preparar_hoja(hoja, "Resumen de inventario por insumo", _lineas(datos), len(titulos))
    _cabecera(hoja, fila_cab, titulos)
    total_valor = Decimal("0")
    hay_valor = False
    for insumo in datos["insumos"]:
        fila = hoja.max_row + 1
        u = insumo["unidad"]
        hoja.cell(fila, c(1), _texto(insumo["categoria"] or "Sin categoría"))
        hoja.cell(fila, c(2), _texto(insumo["nombre"]))
        hoja.cell(fila, c(3), u)
        for columna, clave in enumerate(("saldo_inicial", "entradas", "salidas", "ajustes", "reversiones", "stock_final", "stock_minimo"), start=4):
            _celda_cantidad(hoja, fila, c(columna), insumo[clave], u)
        hoja.cell(fila, c(11), insumo["estado"])
        _celda_cantidad(hoja, fila, c(12), insumo["consumo_diario"], u)
        cobertura = insumo["cobertura"]
        _celda_cobertura(hoja, fila, c(13), cobertura, insumo["cobertura_etiqueta"])
        _celda_soles(hoja, fila, c(14), insumo["costo_promedio"])
        _celda_soles(hoja, fila, c(15), insumo["valor_stock"])
        if insumo["valor_stock"] is not None:
            total_valor += insumo["valor_stock"]
            hay_valor = True
        # Un desactivado se lista como «Desactivado» sin colores de alerta.
        bajo = insumo["estado"] not in ("OK", "Desactivado")
        poca = insumo["activo"] and insumo["datos_suficientes"] and cobertura is not None and cobertura < 3
        if bajo or poca:
            relleno = _CRITICO if insumo["estado"] == "Agotado" else _ALERTA
            for columna in range(1, len(titulos) + 1):
                hoja.cell(fila, c(columna)).fill = relleno
    if datos["insumos"]:
        est.estilizar_cuerpo(hoja, fila_cab + 1, hoja.max_row, c(len(titulos)), largas=[c(2)])
    fila = hoja.max_row + 1
    hoja.cell(fila, c(1), "Total")  # «Total» en la primera columna (Categoría); el resto vacío con el relleno de totales
    _celda_soles(hoja, fila, c(15), total_valor if hay_valor else None)
    est.estilizar_totales(hoja, fila, c(len(titulos)))
    if datos["insumos"]:
        hoja.auto_filter.ref = f"{est.letra(c(1))}{fila_cab}:{est.letra(c(len(titulos)))}{fila - 1}"
    hoja.freeze_panes = f"A{fila_cab + 1}"
    notas = [
        "En color: insumos bajo el mínimo o con menos de 3 días de cobertura (rojo suave: agotados).",
        "Consumo promedio diario = salidas por venta del periodo (menos reversiones) ÷ días con historial. Los días con historial van desde el primer movimiento del insumo en el periodo hasta el fin del periodo (mínimo 1), así que un insumo nuevo no se divide entre todo el periodo.",
        "Días de cobertura = stock final ÷ consumo promedio diario. «Sin consumo»: no hubo salidas por venta. «Más de 90»: alcanza para más de 90 días.",
        "«Pocos datos»: el insumo tiene menos de 7 días de historial o menos de 3 salidas por venta; la cobertura no es confiable, por eso no se resalta ni se usa para sugerir reposición (solo se compara con el stock mínimo).",
        "Reposición sugerida: con datos suficientes, consumo diario × 7 − stock actual; con pocos datos, solo si está bajo el mínimo y la cantidad es stock mínimo × 2 − stock actual.",
    ]
    for i, nota in enumerate(notas):
        est.nota_combinada(hoja, fila + 2 + i, len(titulos), nota, 240)
    est.ajustar_anchos_tabla(hoja, titulos, fila_cab)


def _hoja_kardex(libro, datos):
    hoja = libro.create_sheet("Kardex")
    titulos = ["Fecha", "Tipo", "Documento / Motivo", "Entrada", "Salida", "Saldo", "Costo unitario", "Costo total", "Saldo valorizado"]
    est.preparar_hoja(hoja, "Kardex valorizado", _lineas(datos), len(titulos))
    for insumo in datos["insumos"]:
        u = insumo["unidad"]
        fila = hoja.max_row + 2
        # Cada bloque por insumo ocupa las mismas columnas y el mismo ancho: título, encabezado, movimientos y saldo final.
        hoja.merge_cells(start_row=fila, start_column=c(1), end_row=fila, end_column=c(len(titulos)))
        hoja.cell(fila, c(1), f"{_texto(insumo['nombre'])} · {u} · {_texto(insumo['categoria'] or 'Sin categoría')}")
        est.estilizar_totales(hoja, fila, c(len(titulos)))
        _cabecera(hoja, fila + 1, titulos)
        fila = fila + 2
        primera = fila
        hoja.cell(fila, c(1), _fecha(datos["desde"]))
        hoja.cell(fila, c(3), "Saldo inicial").font = _NEGRITA
        _celda_cantidad(hoja, fila, c(6), insumo["saldo_inicial"], u).font = _NEGRITA
        _celda_soles(hoja, fila, c(9), insumo["saldo_inicial_valorizado"])
        for mov in insumo["movimientos"]:
            fila += 1
            cantidad = Decimal(mov["cantidad"])
            hoja.cell(fila, c(1), fecha_hora_excel(mov["fecha"]))
            hoja.cell(fila, c(2), ETIQUETA_TIPO.get(mov["tipo"], mov["tipo"]))
            hoja.cell(fila, c(3), _texto(mov["documento"]))
            if cantidad >= 0:
                _celda_cantidad(hoja, fila, c(4), cantidad, u)
            else:
                _celda_cantidad(hoja, fila, c(5), -cantidad, u)
            _celda_cantidad(hoja, fila, c(6), mov["stock_resultante"], u)
            _celda_soles(hoja, fila, c(7), mov["costo_unitario"])
            _celda_soles(hoja, fila, c(8), None if mov["costo_total"] is None else abs(mov["costo_total"]))
            _celda_soles(hoja, fila, c(9), mov["saldo_valorizado"])
        fila += 1
        hoja.cell(fila, c(1), _fecha(datos["hasta"]))
        hoja.cell(fila, c(3), "Saldo final")
        _celda_cantidad(hoja, fila, c(6), insumo["stock_final"], u)
        _celda_soles(hoja, fila, c(9), insumo["valor_stock"])
        est.estilizar_cuerpo(hoja, primera, fila - 1, c(len(titulos)), largas=[c(3)])
        est.estilizar_totales(hoja, fila, c(len(titulos)))  # el saldo final cierra el bloque como una fila de totales
    est.ajustar_anchos_tabla(hoja, titulos)


def _hoja_movimientos(libro, datos):
    hoja = libro.create_sheet("Movimientos")
    titulos = ["Fecha", "Insumo", "Categoría", "Tipo", "Documento", "Motivo", "Cantidad", "Unidad", "Saldo después", "Costo unitario", "Costo total", "Responsable"]
    fila_cab = est.preparar_hoja(hoja, "Movimientos de inventario", _lineas(datos), len(titulos))
    _cabecera(hoja, fila_cab, titulos)
    filas = sorted(((mov, insumo) for insumo in datos["insumos"] for mov in insumo["movimientos"]), key=lambda par: (par[0]["fecha"], par[0]["id"]))
    for mov, insumo in filas:
        fila = hoja.max_row + 1
        u = insumo["unidad"]
        hoja.cell(fila, c(1), fecha_hora_excel(mov["fecha"]))
        hoja.cell(fila, c(2), _texto(insumo["nombre"]))
        hoja.cell(fila, c(3), _texto(insumo["categoria"] or "Sin categoría"))
        hoja.cell(fila, c(4), ETIQUETA_TIPO.get(mov["tipo"], mov["tipo"]))
        hoja.cell(fila, c(5), _texto(mov["pedido_codigo"] or SIN_DATO))
        hoja.cell(fila, c(6), _texto(mov["motivo"] or SIN_DATO))
        _celda_cantidad(hoja, fila, c(7), mov["cantidad"], u)
        hoja.cell(fila, c(8), u)
        _celda_cantidad(hoja, fila, c(9), mov["stock_resultante"], u)
        _celda_soles(hoja, fila, c(10), mov["costo_unitario"])
        _celda_soles(hoja, fila, c(11), mov["costo_total"])
        hoja.cell(fila, c(12), _texto(mov["responsable"]))
    if filas:
        est.estilizar_cuerpo(hoja, fila_cab + 1, hoja.max_row, c(len(titulos)), largas=[c(2), c(6)])
    hoja.auto_filter.ref = f"{est.letra(c(1))}{fila_cab}:{est.letra(c(len(titulos)))}{max(hoja.max_row, fila_cab)}"
    hoja.freeze_panes = f"A{fila_cab + 1}"
    est.ajustar_anchos_tabla(hoja, titulos, fila_cab)


def _hoja_reposicion(libro, datos):
    hoja = libro.create_sheet("Reposición sugerida")
    titulos = ["Categoría", "Insumo", "Unidad", "Stock actual", "Stock mínimo", "Consumo promedio diario", "Días de cobertura", "Cantidad sugerida (7 días)"]
    fila_cab = est.preparar_hoja(hoja, "Reposición sugerida", _lineas(datos), len(titulos))
    _cabecera(hoja, fila_cab, titulos)
    for insumo in datos["insumos"]:
        rep = insumo["reposicion"]
        if not rep["necesita"]:
            continue
        fila = hoja.max_row + 1
        u = insumo["unidad"]
        hoja.cell(fila, c(1), _texto(insumo["categoria"] or "Sin categoría"))
        hoja.cell(fila, c(2), _texto(insumo["nombre"]))
        hoja.cell(fila, c(3), u)
        _celda_cantidad(hoja, fila, c(4), insumo["stock_actual"], u)
        _celda_cantidad(hoja, fila, c(5), insumo["stock_minimo"], u)
        _celda_cantidad(hoja, fila, c(6), insumo["consumo_diario"], u)
        _celda_cobertura(hoja, fila, c(7), rep["cobertura"], rep["cobertura_etiqueta"])
        _celda_cantidad(hoja, fila, c(8), rep["sugerida"], u).font = _NEGRITA
    if hoja.max_row == fila_cab:
        hoja.merge_cells(start_row=fila_cab + 1, start_column=c(1), end_row=fila_cab + 1, end_column=c(len(titulos)))
        hoja.cell(fila_cab + 1, c(1), "Ningún insumo necesita reposición en este momento.")
    est.estilizar_cuerpo(hoja, fila_cab + 1, hoja.max_row, c(len(titulos)), largas=[c(2)])
    hoja.auto_filter.ref = f"{est.letra(c(1))}{fila_cab}:{est.letra(c(len(titulos)))}{max(hoja.max_row, fila_cab)}"
    hoja.freeze_panes = f"A{fila_cab + 1}"
    est.ajustar_anchos_tabla(hoja, titulos, fila_cab)


def construir_libro(datos: dict) -> bytes:
    libro = Workbook()
    _hoja_resumen(libro, datos)
    _hoja_kardex(libro, datos)
    _hoja_movimientos(libro, datos)
    _hoja_reposicion(libro, datos)
    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()
