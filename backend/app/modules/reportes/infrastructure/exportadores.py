"""Adaptadores de descarga para HU-50; reciben el resumen D1 ya calculado.

Excel: un libro con una hoja por sección y el estilo común de la marca (`core/infrastructure/estilos_excel.py`, el mismo
del kardex de Inventario). PDF: encabezado y pie en todas las páginas, tablas con los colores de la marca y flujo continuo.
"""
from datetime import date, datetime
from decimal import ROUND_CEILING, Decimal
from io import BytesIO

from fpdf import FPDF
from fpdf.enums import TableCellFillMode
from fpdf.fonts import FontFace
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
from openpyxl.drawing.xdr import XDRPositiveSize2D
from openpyxl.styles import Border, Side

from app.core.domain.tiempo import ahora_columna
from app.core.infrastructure import estilos_excel as est
from app.core.infrastructure.estilos_excel import texto_seguro as texto_seguro_excel  # noqa: F401  (API pública previa)

# Formatos que las pruebas y otros módulos conocen por su nombre histórico.
FORMATO_MONEDA = est.FORMATOS["moneda"]
FORMATO_CANTIDAD = est.FORMATOS["entero"]
FORMATO_FECHA = est.FORMATOS["fecha"]
FORMATO_PORCENTAJE = est.FORMATOS["porcentaje"]

NOTA_PRODUCTOS = (
    "Los productos se muestran a precio de lista; la suma puede superar las ventas netas por los descuentos de cupones."
)
_ETIQUETA_MODALIDAD = {"DELIVERY": "Delivery", "RECOJO": "Recojo", "EN_MESA": "En mesa", "OTRO": "Otra"}
_INDICADORES = (
    # clave, etiqueta, formato, ¿subir es bueno?
    ("ventas_netas", "Ventas netas", "moneda", True),
    ("cantidad_ventas", "Ventas", "entero", True),
    ("ticket_promedio", "Ticket promedio", "moneda", True),
    ("reembolsos", "Reembolsos", "moneda", False),
    ("cancelados", "Cancelados", "entero", False),
)
ANCHO_GRAFICO_CM, ALTO_GRAFICO_CM = 22, 12
ALTO_GRAFICO_PDF, ESPACIO_ANTES_GRAFICO = 42, 5   # mm: área de barras del PDF y respiro fijo tras la tabla anterior
HOJAS = ("Resumen", "Por día", "Por hora", "Por modalidad", "Por método de pago", "Productos", "Por sede")


# ------------------------------------------------------------------ formato peruano
def fecha_peru(valor: str) -> str:
    """AAAA-MM-DD -> dd/mm/aaaa (formato visible en Perú)."""
    try:
        return date.fromisoformat(str(valor)).strftime("%d/%m/%Y")
    except ValueError:
        return str(valor)


def hora_12(hora: int) -> str:
    """Hora entera 0-23 -> «7:00 p. m.» (12 h, hora de Lima)."""
    sufijo = "a. m." if hora < 12 else "p. m."
    return f"{hora % 12 or 12}:00 {sufijo}"


def _texto_pdf(valor: object) -> str:
    """Las fuentes base de fpdf2 son Latin-1; sustituye solo caracteres no representables."""
    return str(valor if valor is not None else "").encode("latin-1", "replace").decode("latin-1")


def _rango(datos: dict) -> str:
    return f"{fecha_peru(datos['rango']['desde'])} al {fecha_peru(datos['rango']['hasta'])}"


def _alcance(datos: dict) -> str:
    return "Todas las sedes" if "por_sede" in datos else "Sede seleccionada"


def _generado(datos: dict) -> str:
    try:
        instante = datetime.fromisoformat(str(datos["generado_en"]))
    except (KeyError, ValueError):
        instante = ahora_columna()
    return est.fecha_hora_lima(instante)


def _variacion_texto(item: dict, con_flecha: bool = True) -> str:
    pct = item.get("variacion_pct")
    if pct is None:
        return "Sin datos previos"
    if item.get("direccion") == "igual":
        return "= 0.0 %"
    if not con_flecha:
        return f"{pct:+.1f} %"
    return f"{'▲' if pct > 0 else '▼'} {abs(pct):.1f} %"


def _fraccion(porcentaje: object) -> float:
    return float(porcentaje or 0) / 100


# ------------------------------------------------------------------ secciones (datos ya preparados para Excel y PDF)
def _sumar(filas: list[tuple], posicion: int) -> Decimal:
    return sum((Decimal(str(f[posicion])) for f in filas), Decimal("0"))


def _seccion_dias(datos: dict) -> dict:
    total = _sumar([(f["monto"],) for f in datos["por_dia"]], 0)
    filas = [
        (f["fecha"], f["cantidad"], f["monto"], (Decimal(f["monto"]) / total) if total else 0)
        for f in datos["por_dia"]
    ]
    return {
        "titulo": "Ventas por día", "cabeceras": ("Fecha", "Pedidos", "Ventas netas", "% del total"),
        "formatos": ("fecha", "entero", "moneda", "porcentaje"), "filas": filas,
        "totales": ("Total", sum(f[1] for f in filas), total, 1 if total else 0),
    }


def _horas_pico(por_hora: list[dict], n: int = 3) -> set[int]:
    con_ventas = [f for f in por_hora if Decimal(str(f["monto"])) > 0]
    return {f["hora"] for f in sorted(con_ventas, key=lambda f: (-Decimal(str(f["monto"])), f["hora"]))[:n]}


def _seccion_horas(datos: dict) -> dict:
    pico = _horas_pico(datos.get("por_hora", []))
    activas = [f for f in datos.get("por_hora", []) if f["cantidad"] or Decimal(str(f["monto"])) != 0]
    filas = [
        (hora_12(f["hora"]), f["cantidad"], f["monto"], _fraccion(f["porcentaje"]), "Hora pico" if f["hora"] in pico else "")
        for f in activas
    ]
    return {
        "titulo": "Ventas por hora del día (hora de Lima)",
        "cabeceras": ("Hora", "Pedidos", "Ventas netas", "% del total", "Observación"),
        "formatos": ("texto", "entero", "moneda", "porcentaje", "texto"), "filas": filas,
        "totales": ("Total", sum(f[1] for f in filas), _sumar(filas, 2), 1 if filas else 0, None),
        "pico": {i for i, f in enumerate(activas) if f["hora"] in pico},
    }


def _seccion_simple(titulo: str, primera: str, filas_origen: list[tuple]) -> dict:
    return {
        "titulo": titulo, "cabeceras": (primera, "Pedidos", "Ventas netas", "% del total"),
        "formatos": ("texto", "entero", "moneda", "porcentaje"), "filas": filas_origen,
        "totales": ("Total", sum(f[1] for f in filas_origen), _sumar(filas_origen, 2), 1 if filas_origen else 0),
    }


def _seccion_modalidad(datos: dict) -> dict:
    return _seccion_simple(
        "Ventas por modalidad", "Modalidad",
        [(_ETIQUETA_MODALIDAD.get(f["modalidad"], f["modalidad"]), f["cantidad"], f["monto"], _fraccion(f["porcentaje"]))
         for f in datos.get("por_modalidad", [])],
    )


def _seccion_metodo(datos: dict) -> dict:
    return _seccion_simple(
        "Ventas por método de pago", "Método",
        [(f["metodo"], f["cantidad"], f["monto"], _fraccion(f.get("porcentaje", 0))) for f in datos["por_metodo"]],
    )


def _seccion_productos(datos: dict) -> dict:
    filas = [(f["nombre"], f["unidades"], f["subtotal"], _fraccion(f.get("porcentaje", 0))) for f in datos["por_producto"]]
    return {
        "titulo": "Productos vendidos", "cabeceras": ("Producto", "Unidades", "Subtotal", "% de las ventas"),
        "formatos": ("texto", "entero", "moneda", "porcentaje"), "filas": filas, "largas": (0,),
        "totales": ("Total", sum(f[1] for f in filas), _sumar(filas, 2), 1 if filas else 0), "nota": NOTA_PRODUCTOS,
    }


def _seccion_sedes(datos: dict) -> dict:
    filas = [
        (f["nombre"], "Sí" if f["activa"] else "No", f["cantidad"], f["monto"], f.get("ticket_promedio", "0.00"),
         _fraccion(f.get("porcentaje", 0)))
        for f in datos["por_sede"]
    ]
    pedidos, monto = sum(f[2] for f in filas), _sumar(filas, 3)
    return {
        "titulo": "Comparativo por sede",
        "cabeceras": ("Sede", "Activa", "Pedidos", "Ventas netas", "Ticket promedio", "% del total"),
        "formatos": ("texto", "texto", "entero", "moneda", "moneda", "porcentaje"), "filas": filas, "largas": (0,),
        "totales": ("Total", None, pedidos, monto, (monto / pedidos) if pedidos else 0, 1 if filas else 0),
    }


# ------------------------------------------------------------------ Excel
class ExportadorReportesArchivos:
    """Excel y PDF consistentes: únicamente presentan la misma respuesta D1."""

    def exportar(self, datos: dict, formato: str) -> bytes:
        if formato == "xlsx":
            return self._excel(datos)
        if formato == "pdf":
            return self._pdf(datos)
        raise ValueError("Formato de exportación no soportado")

    # ---- hoja genérica
    @staticmethod
    def _hoja(libro, nombre: str, datos: dict, titulo: str, columnas: int, primera: bool = False):
        hoja = libro.active if primera else libro.create_sheet()
        hoja.title = nombre
        lineas = [f"Rango: {_rango(datos)}", f"Alcance: {_alcance(datos)}", f"Generado: {_generado(datos)}"]
        return hoja, est.preparar_hoja(hoja, titulo, lineas, columnas)

    def _hoja_tabla(self, libro, nombre: str, datos: dict, seccion: dict, ancho_extra: float = 0.0):
        columnas = len(seccion["cabeceras"])
        hoja, fila = self._hoja(libro, nombre, datos, seccion["titulo"], columnas)
        posiciones = est.escribir_tabla(
            hoja, fila, seccion["cabeceras"], seccion["filas"], seccion["formatos"], totales=seccion["totales"],
            largas=seccion.get("largas", ()),
        )
        for indice in seccion.get("pico", ()):  # horas pico: ámbar suave
            for columna in range(est.COL0, est.COL0 + columnas):
                hoja.cell(posiciones["primera"] + indice, columna).fill = est.relleno(est.AMBAR_SUAVE)
        siguiente = (posiciones["total"] or posiciones["ultima"]) + 2
        if seccion.get("nota"):
            est.nota_combinada(hoja, siguiente, columnas, seccion["nota"])
        ancho_tabla = est.ajustar_anchos_tabla(hoja, seccion["cabeceras"], fila, ancho_extra)
        return hoja, posiciones, ancho_tabla

    # ---- Resumen: tarjetas con comparación
    def _hoja_resumen(self, libro, datos: dict) -> None:
        # 5 tarjetas de 3 columnas base (ancho 16) separadas por 4 columnas angostas.
        ancho_tarjeta, ancho_hueco, n_tarjetas = 3, 1, len(_INDICADORES)  # huecos de ancho 2: el bloque (248) cabe en el objetivo
        columnas = n_tarjetas * ancho_tarjeta + (n_tarjetas - 1) * ancho_hueco
        hoja, fila = self._hoja(libro, "Resumen", datos, "Resumen de ventas", columnas, primera=True)
        comparacion = datos.get("comparacion")
        resumen = datos["resumen"]
        valores = {
            "ventas_netas": resumen["ventas_netas"], "cantidad_ventas": resumen["cantidad_ventas"],
            "ticket_promedio": resumen["ticket_promedio"], "reembolsos": resumen["reembolsos"]["monto"],
            "cancelados": resumen["cancelados"]["cantidad"],
        }
        titulo = "Indicadores del periodo"
        if comparacion:
            periodo = comparacion["periodo_anterior"]
            titulo = f"Comparación con el periodo anterior ({fecha_peru(periodo['desde'])} al {fecha_peru(periodo['hasta'])})"
        hoja.merge_cells(start_row=fila, start_column=est.COL0, end_row=fila, end_column=est.COL0 + columnas - 1)
        hoja.cell(fila, est.COL0, titulo).font = est.fuente(est.T_TITULO, True)
        hoja.cell(fila, est.COL0).alignment = est.CENTRADO
        hoja.row_dimensions[fila].height = est.H_TITULO
        fila += 1
        medio = Side(style="medium", color=est.TERRACOTA)
        for orden, (clave, etiqueta, formato, sube_es_bueno) in enumerate(_INDICADORES):
            c1 = est.COL0 + orden * (ancho_tarjeta + ancho_hueco)
            c2 = c1 + ancho_tarjeta - 1
            item = comparacion[clave] if comparacion else None
            if item is None:
                texto_variacion, color = "", est.GRIS_NEUTRO
            else:
                texto_variacion = _variacion_texto(item)
                if item.get("direccion") in ("sube", "baja"):
                    mejora = (item["direccion"] == "sube") == sube_es_bueno
                    color = est.VERDE_MEJORA if mejora else est.ROJO_EMPEORA
                else:
                    color = est.GRIS_NEUTRO
            previo = ""
            if item is not None:
                previo = "Periodo anterior: " + (
                    f"S/ {Decimal(str(item['anterior'])):,.2f}" if formato == "moneda" else f"{int(item['anterior']):,}"
                )
            filas_tarjeta = (
                (etiqueta, est.fuente(est.T_ENCABEZADO, True), None, 26),
                (valores[clave], est.fuente(22, True), formato, 46),
                (texto_variacion, est.fuente(est.T_ENCABEZADO, True, color), None, 28),
                (previo, est.fuente(est.T_NOTA, False, est.GRIS_NEUTRO), None, 24),
            )
            for desplazamiento, (valor, tipo, fmt, alto) in enumerate(filas_tarjeta):
                numero = fila + desplazamiento
                hoja.merge_cells(start_row=numero, start_column=c1, end_row=numero, end_column=c2)
                celda = est.escribir_celda(hoja, numero, c1, valor, fmt)
                celda.font, celda.alignment = tipo, est.CENTRADO
                hoja.row_dimensions[numero].height = alto
                for columna in range(c1, c2 + 1):
                    cuadro = hoja.cell(numero, columna)
                    cuadro.fill = est.relleno(est.CREMA)
                    cuadro.border = Border(
                        left=medio if columna == c1 else None, right=medio if columna == c2 else None,
                        top=medio if desplazamiento == 0 else None, bottom=medio if desplazamiento == 3 else None,
                    )
        est.nota_combinada(
            hoja, fila + 5, columnas,
            "Los reembolsos y cancelados son informativos y no restan de las ventas netas. En reembolsos y cancelados, "
            "subir es malo: se marca en rojo.", 190,
        )
        # Tarjetas de 3 columnas de ancho 16 y huecos de 3; el bloque se centra con el espaciador de la columna A.
        total = 0.0
        for indice in range(columnas):
            hueco = (indice + 1) % (ancho_tarjeta + ancho_hueco) == 0
            ancho = 2 if hueco else 16
            hoja.column_dimensions[est.letra(est.COL0 + indice)].width = ancho
            total += ancho
        est.centrar_bloque(hoja, total, est.COL0 + columnas)

    def _hoja_dias(self, libro, datos: dict) -> None:
        seccion = _seccion_dias(datos)
        cabeceras = seccion["cabeceras"]
        # El gráfico (22 × 12 cm) va a la derecha de la tabla si el bloque cabe en el ancho objetivo; si no, debajo y centrado.
        ancho_grafico = est.unidades_de_cm(ANCHO_GRAFICO_CM)
        estimado_tabla = len(cabeceras) * est.ANCHO_COLUMNA_MIN
        al_lado = estimado_tabla + est.SEPARACION_GRAFICO + ancho_grafico <= est.ANCHO_OBJETIVO
        hoja, pos, ancho_tabla = self._hoja_tabla(
            libro, "Por día", datos, seccion,
            ancho_extra=(est.SEPARACION_GRAFICO + ancho_grafico) if al_lado else 0.0,
        )
        if not datos["por_dia"]:
            return
        grafico = BarChart()
        grafico.type = "col"
        grafico.title = "Ventas netas por día"
        grafico.x_axis.title = "Fecha"
        grafico.y_axis.title = "Ventas netas (S/)"
        columna_valores = est.COL0 + 2
        grafico.add_data(Reference(hoja, min_col=columna_valores, min_row=pos["cabecera"], max_row=pos["ultima"]), titles_from_data=True)
        grafico.set_categories(Reference(hoja, min_col=est.COL0, min_row=pos["primera"], max_row=pos["ultima"]))
        serie = grafico.series[0]
        serie.graphicalProperties.solidFill = est.TERRACOTA
        serie.graphicalProperties.line.solidFill = est.TERRACOTA
        grafico.legend = None
        grafico.gapWidth = 40
        grafico.x_axis.number_format = "dd/mm"
        grafico.y_axis.number_format = '"S/" #,##0'
        grafico.x_axis.delete = False
        grafico.y_axis.delete = False
        grafico.y_axis.majorGridlines.spPr = GraphicalProperties(ln=LineProperties(solidFill="E5D6BD"))
        grafico.height = ALTO_GRAFICO_CM
        if al_lado:
            # Columna vacía de ancho 4 y el gráfico a continuación, a la altura del encabezado de la tabla.
            grafico.width = ANCHO_GRAFICO_CM
            hoja.column_dimensions[est.letra(est.COL0 + len(cabeceras))].width = est.SEPARACION_GRAFICO
            hoja.add_chart(grafico, f"{est.letra(est.COL0 + len(cabeceras) + 1)}{pos['cabecera']}")
        else:
            # Debajo de la tabla, centrado respecto a ella (y nunca más ancho que la tabla).
            ancho_cm = min(ANCHO_GRAFICO_CM, (est.ancho_px(ancho_tabla) - 10) / 37.8)
            grafico.width = ancho_cm
            desplazamiento = int((est.ancho_px(ancho_tabla) - ancho_cm * 37.8) / 2 * 9525)
            grafico.anchor = OneCellAnchor(
                _from=AnchorMarker(col=est.COL0 - 1, colOff=max(desplazamiento, 0), row=(pos["total"] or pos["ultima"]) + 2, rowOff=0),
                ext=XDRPositiveSize2D(int(ancho_cm * 360000), int(ALTO_GRAFICO_CM * 360000)),
            )
            hoja.add_chart(grafico)

    def _excel(self, datos: dict) -> bytes:
        libro = Workbook()
        self._hoja_resumen(libro, datos)
        self._hoja_dias(libro, datos)
        self._hoja_tabla(libro, "Por hora", datos, _seccion_horas(datos))
        self._hoja_tabla(libro, "Por modalidad", datos, _seccion_modalidad(datos))
        self._hoja_tabla(libro, "Por método de pago", datos, _seccion_metodo(datos))
        self._hoja_tabla(libro, "Productos", datos, _seccion_productos(datos))
        if "por_sede" in datos:
            self._hoja_tabla(libro, "Por sede", datos, _seccion_sedes(datos))
        salida = BytesIO()
        libro.save(salida)
        return salida.getvalue()

    # ------------------------------------------------------------------ PDF
    @staticmethod
    def _valor_pdf(valor: object, formato: str | None) -> str:
        if valor is None:
            return ""
        if formato == "moneda":
            return f"S/ {Decimal(str(valor or 0)):,.2f}"
        if formato == "entero":
            return f"{int(valor or 0):,}"
        if formato == "porcentaje":
            return f"{float(valor or 0) * 100:.1f} %"
        if formato == "fecha":
            return fecha_peru(str(valor))
        return _texto_pdf(valor)

    def _tabla_pdf(self, pdf: "_PDF", seccion: dict, anchos: tuple[float, ...] | None = None) -> None:
        """Tabla con encabezado de marca, filas alternadas, texto ajustado a su columna y total en negrita."""
        cabeceras, formatos = seccion["cabeceras"], seccion["formatos"]
        filas = seccion["filas"]
        alto_fila = 6.2  # línea de 5 mm más el relleno interno de la celda
        alto_estimado = 9 + alto_fila * (len(filas) + 2) + (8 if seccion.get("nota") else 0)
        util = pdf.h - pdf.t_margin - pdf.b_margin
        # Una sección corta se mantiene junta; una larga fluye entre páginas con el encabezado repetido.
        necesario = alto_estimado if alto_estimado <= util * 0.55 else 9 + alto_fila * 4
        if pdf.will_page_break(necesario):
            pdf.add_page()
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(*_rgb(est.ESPRESSO))
        pdf.cell(0, 8, _texto_pdf(seccion["titulo"]), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", size=8.5)
        pdf.set_draw_color(*_rgb(est.COLOR_BORDE))
        pdf.set_line_width(0.2)
        encabezado = FontFace(emphasis="BOLD", color=_rgb(est.BLANCO), fill_color=_rgb(est.ESPRESSO))
        with pdf.table(
            col_widths=anchos or tuple([1] * len(cabeceras)), text_align="CENTER", headings_style=encabezado,
            cell_fill_color=_rgb(est.BLANCO), cell_fill_mode=TableCellFillMode.ALL, line_height=5,
            padding=0.6,
        ) as tabla:
            fila = tabla.row()
            for titulo in cabeceras:
                fila.cell(_texto_pdf(titulo))
            if not filas:
                fila = tabla.row()
                fila.cell("Sin datos en el periodo.", colspan=len(cabeceras),
                          style=FontFace(color=_rgb(est.ESPRESSO), fill_color=_rgb(est.BLANCO)))
            for numero, datos_fila in enumerate(filas):
                fila = tabla.row()
                # Relleno explícito de cada celda: blanco y crema alternados, texto espresso. No se hereda el color de
                # relleno vigente del documento (el gráfico de barras lo deja en terracota).
                estilo_fila = FontFace(color=_rgb(est.ESPRESSO), fill_color=_rgb(est.CREMA if numero % 2 else est.BLANCO))
                for valor, formato in zip(datos_fila, formatos):
                    fila.cell(self._valor_pdf(valor, formato), style=estilo_fila)
            if filas and seccion.get("totales"):
                estilo = FontFace(emphasis="BOLD", color=_rgb(est.ESPRESSO), fill_color=_rgb(est.FONDO_TOTAL))
                fila = tabla.row()
                for valor, formato in zip(seccion["totales"], formatos):
                    fila.cell(self._valor_pdf(valor, formato), style=estilo)
        if seccion.get("nota"):
            pdf.set_font("Helvetica", "I", 8)
            pdf.set_text_color(*_rgb(est.GRIS_NEUTRO))
            pdf.multi_cell(0, 4.5, _texto_pdf(seccion["nota"]), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(4)

    def _comparacion_pdf(self, pdf: "_PDF", datos: dict) -> None:
        comparacion = datos.get("comparacion")
        if not comparacion:
            return
        periodo = comparacion["periodo_anterior"]
        filas = []
        for clave, etiqueta, formato, _sube_es_bueno in _INDICADORES:
            item = comparacion[clave]
            filas.append((etiqueta, item["actual"], item["anterior"], _variacion_texto(item, con_flecha=False)))
        self._tabla_pdf(pdf, {
            "titulo": f"Comparación con el periodo anterior ({fecha_peru(periodo['desde'])} al {fecha_peru(periodo['hasta'])})",
            "cabeceras": ("Indicador", "Actual", "Periodo anterior", "Variación"),
            "formatos": ("texto", "texto", "texto", "texto"),
            "filas": [
                (e, self._valor_pdf(a, f), self._valor_pdf(b, f), v)
                for (e, a, b, v), (_c, _e, f, _s) in zip(filas, _INDICADORES)
            ],
        })

    def _grafico_dias_pdf(self, pdf: "_PDF", por_dia: list[dict]) -> None:
        """Gráfico de barras simple (rectángulos de fpdf2, sin dependencias nuevas)."""
        maximo = max((Decimal(f["monto"]) for f in por_dia), default=Decimal("0"))
        if maximo <= 0:
            return
        # Altura completa del bloque: título (8) + 2 + área (ALTO) + etiquetas de fechas y respiro (8). Si no cabe, pasa
        # a la página siguiente junto con su título; si cabe, deja un espacio fijo tras la tabla anterior.
        alto = ALTO_GRAFICO_PDF
        if pdf.will_page_break(ESPACIO_ANTES_GRAFICO + 8 + 2 + alto + 8):
            pdf.add_page()
        else:
            pdf.ln(ESPACIO_ANTES_GRAFICO)
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(*_rgb(est.ESPRESSO))
        pdf.cell(0, 8, "Ventas netas por día", new_x="LMARGIN", new_y="NEXT")
        x0, y0 = pdf.l_margin + 22, pdf.get_y() + 2
        ancho = pdf.w - pdf.l_margin - pdf.r_margin - 24
        paso, tope = _escala_pdf(maximo)
        pdf.set_font("Helvetica", size=7.5)
        pdf.set_draw_color(*_rgb(est.COLOR_BORDE))
        pdf.set_line_width(0.2)
        marca = Decimal("0")
        while marca <= tope:
            y = y0 + alto - float(marca / tope) * alto
            pdf.line(x0, y, x0 + ancho, y)
            pdf.set_xy(pdf.l_margin, y - 1.8)
            pdf.cell(20, 3.6, f"S/ {marca:,.0f}", align="R")
            marca += paso
        n = len(por_dia)
        ranura = ancho / n
        barra = max(min(ranura * 0.75, 6), 0.3)
        pdf.set_fill_color(*_rgb(est.TERRACOTA))
        for indice, fila in enumerate(por_dia):
            altura = min(float(Decimal(fila["monto"]) / tope) * alto, alto)  # nunca fuera del rectángulo del gráfico
            if altura > 0:
                pdf.rect(x0 + indice * ranura + (ranura - barra) / 2, y0 + alto - altura, barra, altura, style="F")
        pdf.set_text_color(*_rgb(est.GRIS_NEUTRO))
        saltos = max(1, -(-n // 8))
        for indice in range(0, n, saltos):
            pdf.set_xy(x0 + indice * ranura - 6 + ranura / 2, y0 + alto + 1)
            pdf.cell(12, 3.6, fecha_peru(por_dia[indice]["fecha"])[:5], align="C")
        pdf.set_fill_color(*_rgb(est.BLANCO))
        pdf.set_text_color(*_rgb(est.ESPRESSO))
        pdf.set_y(y0 + alto + 8)

    def _pdf(self, datos: dict) -> bytes:
        pdf = _PDF(_rango(datos), _alcance(datos), _generado(datos))
        pdf.set_compression(False)
        pdf.set_title("Reporte de ventas")
        pdf.set_author("Raíz Andina")
        pdf.add_page()
        resumen = datos["resumen"]
        self._tabla_pdf(pdf, {
            "titulo": "Resumen", "cabeceras": ("Ventas netas", "Ventas", "Ticket promedio", "Reembolsos", "Cancelados"),
            "formatos": ("moneda", "entero", "moneda", "moneda", "entero"),
            "filas": [(resumen["ventas_netas"], resumen["cantidad_ventas"], resumen["ticket_promedio"],
                       resumen["reembolsos"]["monto"], resumen["cancelados"]["cantidad"])],
        })
        self._comparacion_pdf(pdf, datos)
        if "por_modalidad" in datos:
            self._tabla_pdf(pdf, _seccion_modalidad(datos))
        self._tabla_pdf(pdf, _seccion_metodo(datos))
        if "por_hora" in datos:
            self._tabla_pdf(pdf, _seccion_horas(datos), (1.4, 1, 1.4, 1, 1.2))
        if "por_sede" in datos:
            self._tabla_pdf(pdf, _seccion_sedes(datos), (3, 0.9, 1, 1.5, 1.5, 1.1))
        self._grafico_dias_pdf(pdf, datos["por_dia"])
        dias = _seccion_dias(datos)
        con_ventas = [f for f in dias["filas"] if Decimal(str(f[2])) > 0 or f[1]]
        sin_ventas = len(dias["filas"]) - len(con_ventas)
        dias_visibles = {**dias, "filas": con_ventas, "titulo": "Ventas por día (solo días con ventas)"}
        self._tabla_pdf(pdf, dias_visibles)
        pdf.set_font("Helvetica", "I", 8.5)
        pdf.set_text_color(*_rgb(est.GRIS_NEUTRO))
        pdf.cell(0, 5, _texto_pdf(f"{sin_ventas} {'día sin ventas' if sin_ventas == 1 else 'días sin ventas'} en el rango."),
                 new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)
        self._tabla_pdf(pdf, _seccion_productos(datos), (3.2, 1, 1.3, 1.3))
        return bytes(pdf.output())


def _rgb(hexa: str) -> tuple[int, int, int]:
    return int(hexa[0:2], 16), int(hexa[2:4], 16), int(hexa[4:6], 16)


def _escala_pdf(maximo: Decimal) -> tuple[Decimal, Decimal]:
    """Paso «redondo» y tope del eje vertical: el tope siempre es ≥ máximo (3 a 5 marcas con el cero).

    Entre los pasos 1, 1.25, 2, 2.5 y 5 × 10^n (enteros) elige el de menor tope: 1 432 → 1 500; 208 → 250; 57 → 60.
    (La versión anterior calculaba el techo con `//` de Decimal, que trunca hacia cero y dejaba el tope por debajo.)
    """
    mejor: tuple[Decimal, Decimal] | None = None
    for exponente in range(0, 13):
        for base in (Decimal(1), Decimal("1.25"), Decimal(2), Decimal("2.5"), Decimal(5)):
            paso = base * (Decimal(10) ** exponente)
            if paso % 1:
                continue
            intervalos = max(int((maximo / paso).to_integral_value(rounding=ROUND_CEILING)), 2)
            if intervalos <= 4 and (mejor is None or paso * intervalos < mejor[1]):
                mejor = (paso, paso * intervalos)
    return mejor or (maximo, maximo)


class _PDF(FPDF):
    """Encabezado (marca, rango, alcance y generación) y pie «Página X de Y» en todas las páginas."""

    def __init__(self, rango: str, alcance: str, generado: str) -> None:
        super().__init__(format="A4")
        self._rango, self._alcance, self._generado = rango, alcance, generado
        self.set_auto_page_break(auto=True, margin=16)
        self.set_margins(12, 30, 12)
        self.alias_nb_pages()

    def header(self) -> None:
        self.set_fill_color(*_rgb(est.TERRACOTA))
        self.rect(0, 0, self.w, 15, style="F")
        self.set_xy(12, 3.5)
        self.set_font("Helvetica", "B", 13)
        self.set_text_color(*_rgb(est.BLANCO))
        self.cell(0, 8, "Raíz Andina · Reporte de ventas", new_x="LMARGIN", new_y="NEXT")
        self.set_xy(12, 17)
        self.set_font("Helvetica", size=8.5)
        self.set_text_color(*_rgb(est.ESPRESSO))
        self.cell(0, 4.5, _texto_pdf(f"Rango: {self._rango}   ·   Alcance: {self._alcance}"), new_x="LMARGIN", new_y="NEXT")
        self.cell(0, 4.5, _texto_pdf(f"Generado: {self._generado} (hora de Lima)"), new_x="LMARGIN", new_y="NEXT")
        self.set_y(30)

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font("Helvetica", size=8.5)
        self.set_text_color(*_rgb(est.GRIS_NEUTRO))
        self.cell(0, 6, _texto_pdf(f"Página {self.page_no()} de {{nb}}"), align="C")
