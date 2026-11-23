"""Estilo común de los libros Excel de Raíz Andina (Reportes y kardex de Inventario).

Un solo lugar define el aspecto: contenido centrado en la ventana, banner terracota con la marca, encabezados espresso,
cuerpo centrado con bordes finos y filas alternadas, fila de totales, Calibri grande, sin cuadrícula, filtros, paneles
congelados e impresión horizontal. Solo presenta datos ya calculados; no consulta ni calcula nada.

Composición: la columna A queda vacía y ancha (espaciador izquierdo) y el contenido empieza en la columna B (`COL0`), de modo
que el bloque (banner, tabla y gráfico) se ve centrado al abrir el archivo, sin mover ni ensanchar nada.
"""
import math
from datetime import date, datetime
from decimal import Decimal
from typing import Iterable, Sequence

from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.properties import PageSetupProperties

# Paleta de la marca.
TERRACOTA = "9C4A1E"
ESPRESSO = "2E1C12"
CREMA = "FBF3E6"
BLANCO = "FFFFFF"
COLOR_BORDE = "D9C7A8"
FONDO_TOTAL = "EBDCC3"
AMBAR_SUAVE = "FBE3A6"
VERDE_MEJORA = "2F6B4F"
ROJO_EMPEORA = "A03A2A"
GRIS_NEUTRO = "50382A"

FORMATOS = {
    "texto": "@",
    "moneda": '"S/" #,##0.00',
    "entero": "#,##0",
    "decimal": "#,##0.000",
    "fecha": "dd/mm/yyyy",
    "porcentaje": "0.0 %",
}

# ---- Composición -------------------------------------------------------------------------------------------
# Ancho objetivo del bloque de contenido, en unidades de ancho de columna de Excel (1 unidad ≈ 7 px a zoom 100 %).
# 250 unidades ≈ 1 755 px: cabe en una ventana de unos 1 900 px y deja el bloque centrado. El espaciador izquierdo vale
# max(3, (ANCHO_OBJETIVO − ancho_del_bloque) / 2); un bloque más ancho que el objetivo queda pegado al margen mínimo.
ANCHO_OBJETIVO = 250
COL0 = 2                      # el contenido empieza en la columna B; la A es el espaciador
ANCHO_ESPACIADOR_MIN = 3
ANCHO_ESPACIADOR_DERECHO = 3
ANCHO_COLUMNA_MIN = 18
ANCHO_COLUMNA_MAX = 48
HOLGURA_ENCABEZADO = 6        # el botón del filtro automático no debe tapar el título de la columna
HOLGURA_VALOR = 4
SEPARACION_GRAFICO = 4        # columna vacía entre la tabla y el gráfico
PX_POR_UNIDAD = 7
ZOOM_MIN = 70                 # una hoja ancha nunca baja de este zoom
COLUMNAS_CON_MINIMO = 8       # hasta este número de columnas, cada una mide al menos ANCHO_COLUMNA_MIN

# ---- Tamaños (Calibri) y alturas de fila --------------------------------------------------------------------
T_BANNER, T_TITULO, T_META, T_ENCABEZADO, T_CUERPO, T_TOTAL, T_NOTA = 22, 15, 12, 13, 12, 12, 11
H_MARGEN, H_BANNER, H_TITULO, H_META, H_ENCABEZADO, H_CUERPO, H_TOTAL = 14, 40, 26, 20, 34, 28, 30

_LADO = Side(style="thin", color=COLOR_BORDE)
BORDE_FINO = Border(left=_LADO, right=_LADO, top=_LADO, bottom=_LADO)
BORDE_TOTAL = Border(left=_LADO, right=_LADO, bottom=_LADO, top=Side(style="medium", color=ESPRESSO))
CENTRADO = Alignment(horizontal="center", vertical="center", wrap_text=False)
CENTRADO_AJUSTADO = Alignment(horizontal="center", vertical="center", wrap_text=True)


def relleno(color: str) -> PatternFill:
    return PatternFill("solid", fgColor=color)


def fuente(tamano: int = T_CUERPO, negrita: bool = False, color: str = ESPRESSO, cursiva: bool = False) -> Font:
    return Font(name="Calibri", size=tamano, bold=negrita, italic=cursiva, color=color)


def texto_seguro(valor: object) -> str:
    """Evita que un texto controlado por usuarios se ejecute como fórmula al abrir el libro."""
    texto = str(valor if valor is not None else "")
    return "'" + texto if texto.startswith(("=", "+", "-", "@")) else texto


def fecha_hora_lima(valor: datetime) -> str:
    """«dd/mm/aaaa 9:05 p. m.» con la hora de Lima en 12 h."""
    from app.core.domain.tiempo import a_columna, formatear_hora_12h

    local = a_columna(valor)
    return f"{local:%d/%m/%Y} {formatear_hora_12h(local)}"


def ancho_px(unidades: float) -> int:
    return int(unidades * PX_POR_UNIDAD + 5)


def unidades_de_cm(cm: float) -> float:
    """Ancho de columna equivalente a `cm` centímetros (96 ppp ≈ 37.8 px/cm)."""
    return (cm * 37.8 - 5) / PX_POR_UNIDAD


def letra(columna: int) -> str:
    return get_column_letter(columna)


# ------------------------------------------------------------------ hoja: banner, vista, impresión
def _combinar(hoja, fila: int, columnas: int, texto: str, tipo: Font, fondo: str | None, alto: float) -> None:
    fin = COL0 + columnas - 1
    if columnas > 1:
        hoja.merge_cells(start_row=fila, start_column=COL0, end_row=fila, end_column=fin)
    celda = hoja.cell(fila, COL0, texto)
    celda.font, celda.alignment = tipo, CENTRADO
    if fondo:
        for columna in range(COL0, fin + 1):
            hoja.cell(fila, columna).fill = relleno(fondo)
    hoja.row_dimensions[fila].height = alto


def preparar_hoja(hoja, titulo: str, lineas: Sequence[str], columnas: int, color_pestana: str = TERRACOTA) -> int:
    """Margen superior, banner «Raíz Andina», título y metadatos combinados sobre el ancho de la tabla.

    `columnas` es el número de columnas del bloque (la tabla). Devuelve la primera fila libre (con una en blanco antes).
    """
    hoja.sheet_view.showGridLines = False
    hoja.sheet_view.zoomScale = 100
    hoja.sheet_view.zoomScaleNormal = 100
    hoja.sheet_properties.tabColor = color_pestana
    hoja.page_setup.orientation = "landscape"
    hoja.page_setup.fitToWidth = 1
    hoja.page_setup.fitToHeight = 0
    hoja.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    hoja.print_options.horizontalCentered = True
    hoja.row_dimensions[1].height = H_MARGEN
    _combinar(hoja, 2, columnas, "Raíz Andina", fuente(T_BANNER, True, BLANCO), TERRACOTA, H_BANNER)
    _combinar(hoja, 3, columnas, titulo, fuente(T_TITULO, True), None, H_TITULO)
    for indice, linea in enumerate(lineas):
        _combinar(hoja, 4 + indice, columnas, linea, fuente(T_META), None, H_META)
    return 4 + len(lineas) + 1


# ------------------------------------------------------------------ estilos de tabla
def estilizar_encabezado(hoja, fila: int, columna_fin: int, columna_ini: int = COL0) -> None:
    for columna in range(columna_ini, columna_fin + 1):
        celda = hoja.cell(fila, columna)
        celda.font = fuente(T_ENCABEZADO, True, BLANCO)
        celda.fill = relleno(ESPRESSO)
        celda.alignment = CENTRADO
        celda.border = BORDE_FINO
    hoja.row_dimensions[fila].height = H_ENCABEZADO


def estilizar_cuerpo(hoja, fila_ini: int, fila_fin: int, columna_fin: int, columna_ini: int = COL0,
                     largas: Iterable[int] = ()) -> None:
    """Bordes finos en todas las celdas, filas alternadas (blanco y crema) y texto centrado sin ajuste de texto.

    `largas` son columnas absolutas de texto largo (Producto, Sede, Insumo, Motivo): solo ellas ajustan el texto.
    Respeta un relleno ya puesto (alertas, horas pico) y las negritas existentes.
    """
    largas = set(largas)
    for indice, fila in enumerate(range(fila_ini, fila_fin + 1)):
        for columna in range(columna_ini, columna_fin + 1):
            celda = hoja.cell(fila, columna)
            celda.border = BORDE_FINO
            celda.alignment = CENTRADO_AJUSTADO if columna in largas else CENTRADO
            celda.font = fuente(T_CUERPO, bool(celda.font and celda.font.b))
            if celda.fill is None or celda.fill.fill_type is None:
                celda.fill = relleno(CREMA if indice % 2 else BLANCO)
        hoja.row_dimensions[fila].height = H_CUERPO


def estilizar_totales(hoja, fila: int, columna_fin: int, columna_ini: int = COL0) -> None:
    for columna in range(columna_ini, columna_fin + 1):
        celda = hoja.cell(fila, columna)
        celda.font = fuente(T_TOTAL, True)
        celda.fill = relleno(FONDO_TOTAL)
        celda.border = BORDE_TOTAL
        celda.alignment = CENTRADO
    hoja.row_dimensions[fila].height = H_TOTAL


def escribir_celda(hoja, fila: int, columna: int, valor, formato: str | None = None):
    """Escribe un valor con su formato (`FORMATOS`): soles, enteros, fechas ISO y porcentajes como fracción."""
    if formato == "moneda":
        valor = Decimal(str(valor or 0))
    elif formato == "entero":
        valor = int(valor or 0)
    elif formato == "porcentaje":
        valor = float(valor or 0)
    elif formato == "fecha" and isinstance(valor, str):
        try:
            valor = date.fromisoformat(valor)
        except ValueError:
            formato = None
    elif isinstance(valor, str):
        valor = texto_seguro(valor)
    celda = hoja.cell(fila, columna, valor)
    if formato in FORMATOS and formato != "texto":
        celda.number_format = FORMATOS[formato]
    return celda


def escribir_tabla(
    hoja,
    fila: int,
    cabeceras: Sequence[str],
    filas: Iterable[Sequence],
    formatos: Sequence[str | None],
    *,
    totales: Sequence | None = None,
    largas: Iterable[int] = (),
    mensaje_vacio: str = "Sin datos en el periodo.",
    filtro: bool = True,
    congelar: bool = True,
) -> dict:
    """Tabla completa desde la columna B: encabezado, cuerpo estilizado, totales opcionales, filtro y panel congelado.

    `largas` son índices (desde 0) de las columnas de texto largo. Devuelve `{cabecera, primera, ultima, total}` (filas).
    """
    columnas = len(cabeceras)
    fin = COL0 + columnas - 1
    for indice, titulo in enumerate(cabeceras):
        hoja.cell(fila, COL0 + indice, titulo)
    estilizar_encabezado(hoja, fila, fin)
    filas = list(filas)
    primera = fila + 1
    for desplazamiento, datos in enumerate(filas):
        for indice, valor in enumerate(datos):
            escribir_celda(hoja, primera + desplazamiento, COL0 + indice, valor, formatos[indice])
    if not filas:
        hoja.merge_cells(start_row=primera, start_column=COL0, end_row=primera, end_column=fin)
        hoja.cell(primera, COL0, mensaje_vacio)
    ultima = primera + max(len(filas), 1) - 1
    estilizar_cuerpo(hoja, primera, ultima, fin, largas=[COL0 + i for i in largas])
    fila_total = None
    if totales is not None and filas:
        fila_total = ultima + 1
        for indice, valor in enumerate(totales):
            if valor is not None:
                escribir_celda(hoja, fila_total, COL0 + indice, valor, formatos[indice])
        estilizar_totales(hoja, fila_total, fin)
    if filtro and filas:
        hoja.auto_filter.ref = f"{letra(COL0)}{fila}:{letra(fin)}{ultima}"
    if congelar:
        hoja.freeze_panes = f"A{fila + 1}"
    return {"cabecera": fila, "primera": primera, "ultima": ultima, "total": fila_total}


# ------------------------------------------------------------------ anchos y centrado del bloque
def _largo_visible(celda) -> int:
    """Largo aproximado del texto tal como se ve (con su formato numérico)."""
    valor = celda.value
    if valor is None:
        return 0
    if isinstance(valor, bool):
        return 2
    if isinstance(valor, (date, datetime)):
        return 10
    if isinstance(valor, (int, float, Decimal)):
        formato = celda.number_format or ""
        if "S/" in formato:
            return len(f"S/ {float(valor):,.2f}")
        if "%" in formato:
            return len(f"{float(valor) * 100:.1f} %")
        decimales = len(formato.split(".")[1].rstrip('"% ')) if "." in formato else 0
        return len(f"{float(valor):,.{decimales}f}")
    return len(str(valor))


def ajustar_anchos_tabla(hoja, cabeceras: Sequence[str], fila_ini: int = 1, ancho_extra: float = 0.0) -> float:
    """Ancho de cada columna de la tabla y centrado del bloque. Devuelve el ancho total de las columnas de la tabla.

    Cada columna: mínimo 18; al menos largo del encabezado + 6 (el botón del filtro no tapa el título) y largo del valor
    más largo + 4; máximo 48. Las celdas combinadas (banner, notas) no cuentan.
    `ancho_extra` suma lo que ocupa al lado de la tabla (separación + gráfico) para centrar todo el bloque.
    """
    # Hojas con pocas columnas: mínimo 18. Hojas anchas: solo lo que pide el contenido (encabezado + 6, valor + 4).
    minimo = ANCHO_COLUMNA_MIN if len(cabeceras) <= COLUMNAS_CON_MINIMO else 0
    anchos = [max(minimo, len(texto) + HOLGURA_ENCABEZADO) for texto in cabeceras]
    for fila in hoja.iter_rows(min_row=fila_ini, min_col=COL0, max_col=COL0 + len(cabeceras) - 1):
        for celda in fila:
            if celda.value is None or celda.coordinate in hoja.merged_cells:
                continue
            posicion = celda.column - COL0
            anchos[posicion] = max(anchos[posicion], _largo_visible(celda) + HOLGURA_VALOR)
    anchos = [min(ancho, ANCHO_COLUMNA_MAX) for ancho in anchos]
    for posicion, ancho in enumerate(anchos):
        hoja.column_dimensions[letra(COL0 + posicion)].width = ancho
    centrar_bloque(hoja, sum(anchos) + ancho_extra, COL0 + len(cabeceras))
    return sum(anchos)


def zoom_para(ancho_bloque: float) -> int:
    """100 si el bloque cabe en `ANCHO_OBJETIVO`; si no, max(70, min(100, floor(objetivo / bloque × 100)))."""
    if ancho_bloque <= ANCHO_OBJETIVO:
        return 100
    return max(ZOOM_MIN, min(100, math.floor(ANCHO_OBJETIVO / ancho_bloque * 100)))


def centrar_bloque(hoja, ancho_bloque: float, columna_derecha: int | None = None) -> float:
    """Zoom de la hoja y ancho del espaciador izquierdo (columna A) para centrar el bloque en `ANCHO_OBJETIVO`.

    El zoom reduce las hojas anchas para que el bloque quepa sin desplazamiento horizontal. El espaciador se calcula con el
    ancho efectivo (después del zoom) y se expresa en unidades de la hoja; el derecho es pequeño.
    """
    zoom = zoom_para(ancho_bloque)
    hoja.sheet_view.zoomScale = hoja.sheet_view.zoomScaleNormal = zoom
    efectivo = ancho_bloque * zoom / 100
    izquierdo = max(ANCHO_ESPACIADOR_MIN, (ANCHO_OBJETIVO - efectivo) / 2 * 100 / zoom)
    hoja.column_dimensions["A"].width = izquierdo
    # Vista inicial: arriba a la izquierda y con la celda activa en B1 (se fija al final: el panel congelado ya existe).
    hoja.sheet_view.topLeftCell = "A1"
    for seleccion in hoja.sheet_view.selection:
        seleccion.activeCell, seleccion.sqref = "B1", "B1"
    if columna_derecha:
        hoja.column_dimensions[letra(columna_derecha)].width = ANCHO_ESPACIADOR_DERECHO
    return izquierdo


def nota_combinada(hoja, fila: int, columnas: int, texto: str, caracteres_por_linea: int | None = None) -> None:
    """Nota al pie en una fila combinada de todo el ancho de la tabla, con ajuste de texto."""
    hoja.merge_cells(start_row=fila, start_column=COL0, end_row=fila, end_column=COL0 + columnas - 1)
    celda = hoja.cell(fila, COL0, texto)
    celda.font = fuente(T_NOTA, False, GRIS_NEUTRO, cursiva=True)
    celda.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
    por_linea = caracteres_por_linea or max(40, int(columnas * ANCHO_COLUMNA_MIN * 1.05))
    hoja.row_dimensions[fila].height = 18 * max(1, -(-len(texto) // por_linea))
