"""Verificación común del diseño de los Excel de la marca (Reportes y kardex de Inventario), con openpyxl.

Cada regla corresponde a la especificación: bloque centrado desde la columna B, tamaños, alturas, anchos, centrado y banner.
"""
from openpyxl.utils import get_column_letter

from app.core.infrastructure import estilos_excel as est

ESPRESSO, TERRACOTA = "00" + est.ESPRESSO, "00" + est.TERRACOTA
FONDO_TOTAL = "00" + est.FONDO_TOTAL


def _clase(hoja, fila):
    celda = hoja.cell(fila, est.COL0)
    if celda.fill.fgColor.rgb == ESPRESSO:
        return "encabezado"
    if celda.fill.fgColor.rgb == FONDO_TOTAL and celda.border.top.style == "medium":
        return "total"
    if celda.border.left.style == "thin" and celda.fill.fill_type:
        return "cuerpo"
    return None


def verificar_composicion(hoja, columnas: int, *, largas=(), ancho_extra: float = 0.0, tiene_tabla: bool = True) -> dict:
    """Comprueba composición, zoom, banner, anchos, fuentes, alturas y alineación. Devuelve las filas por clase."""
    nombre = hoja.title
    # --- composición: A vacía y ancha, contenido desde B, fila 1 vacía y baja
    assert all(hoja.cell(fila, 1).value is None for fila in range(1, hoja.max_row + 1)), nombre
    ancho_a = hoja.column_dimensions["A"].width
    assert ancho_a >= est.ANCHO_ESPACIADOR_MIN, nombre
    assert all(hoja.cell(1, columna).value is None for columna in range(1, hoja.max_column + 1)), nombre
    assert hoja.row_dimensions[1].height == est.H_MARGEN, nombre
    assert hoja["B2"].value == "Raíz Andina", nombre
    bloque = sum(hoja.column_dimensions[get_column_letter(est.COL0 + i)].width for i in range(columnas)) + ancho_extra
    assert hoja.sheet_view.zoomScale == est.zoom_para(bloque), nombre   # 100 si cabe; si no, entre 70 y 100
    assert 70 <= hoja.sheet_view.zoomScale <= 100 and (bloque * hoja.sheet_view.zoomScale / 100 <= est.ANCHO_OBJETIVO or hoja.sheet_view.zoomScale == 70), nombre
    assert hoja.sheet_view.selection[0].activeCell == "B1" and hoja.sheet_view.topLeftCell == "A1", nombre

    # --- banner: combinado exactamente sobre el ancho de la tabla (B hasta la última columna)
    banner = next(r for r in hoja.merged_cells.ranges if r.min_row == 2)
    assert (banner.min_col, banner.max_col) == (est.COL0, est.COL0 + columnas - 1), nombre
    assert hoja["B2"].font.size == est.T_BANNER and hoja["B2"].font.b and hoja["B2"].font.name == "Calibri"
    assert hoja["B2"].fill.fgColor.rgb == TERRACOTA and hoja.row_dimensions[2].height == est.H_BANNER
    assert hoja["B3"].font.size == est.T_TITULO and hoja["B3"].font.b and hoja.row_dimensions[3].height == est.H_TITULO
    for fila in (4, 5, 6):
        assert hoja.cell(fila, est.COL0).font.size == est.T_META and hoja.row_dimensions[fila].height == est.H_META
        assert hoja.cell(fila, est.COL0).alignment.horizontal == "center"
    assert hoja["B2"].alignment.horizontal == "center" and hoja["B3"].alignment.horizontal == "center"

    # --- anchos: mínimo 18, encabezado + 6 y tope 48 en cada columna de la tabla
    resultado = {"encabezado": [], "cuerpo": [], "total": []}
    for fila in range(7, hoja.max_row + 1):
        clase = _clase(hoja, fila)
        if clase:
            resultado[clase].append(fila)
    if not tiene_tabla:
        return resultado
    assert resultado["encabezado"], nombre
    fila_cab = resultado["encabezado"][0]
    for columna in range(est.COL0, est.COL0 + columnas):
        ancho = hoja.column_dimensions[get_column_letter(columna)].width
        titulo = str(hoja.cell(fila_cab, columna).value)
        minimo = est.ANCHO_COLUMNA_MIN if columnas <= est.COLUMNAS_CON_MINIMO else 0   # hojas anchas: solo lo que pide el contenido
        assert minimo <= ancho <= est.ANCHO_COLUMNA_MAX, (nombre, columna, ancho)
        assert ancho >= min(len(titulo) + est.HOLGURA_ENCABEZADO, est.ANCHO_COLUMNA_MAX), (nombre, titulo, ancho)

    # --- fuentes, alturas, alineación y ajuste de texto
    largas = {est.COL0 + i for i in largas}
    for clase, tamano, alto, negrita in (("encabezado", est.T_ENCABEZADO, est.H_ENCABEZADO, True),
                                          ("cuerpo", est.T_CUERPO, est.H_CUERPO, None),
                                          ("total", est.T_TOTAL, est.H_TOTAL, True)):
        for fila in resultado[clase]:
            assert hoja.row_dimensions[fila].height == alto, (nombre, clase, fila)
            for columna in range(est.COL0, est.COL0 + columnas):
                celda = hoja.cell(fila, columna)
                if celda.coordinate in hoja.merged_cells and celda.value is None:
                    continue
                assert celda.font.name == "Calibri" and celda.font.size == tamano, (nombre, celda.coordinate)
                if negrita:
                    assert celda.font.b, (nombre, celda.coordinate)
                assert celda.alignment.horizontal == "center" and celda.alignment.vertical == "center", (nombre, celda.coordinate)
                ajusta = bool(celda.alignment.wrap_text)
                if clase == "cuerpo":
                    assert ajusta == (columna in largas), (nombre, celda.coordinate, ajusta)
                else:
                    assert not ajusta, (nombre, celda.coordinate)
                for lado in (celda.border.left, celda.border.right, celda.border.bottom):
                    assert lado.style == "thin" and lado.color.rgb == "00" + est.COLOR_BORDE, (nombre, celda.coordinate)
    return resultado
