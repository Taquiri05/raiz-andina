"""Diseño de las exportaciones de Reportes: Excel centrado, grande y legible con el estilo común de la marca, y PDF continuo."""
import re
import zipfile
from decimal import Decimal
from io import BytesIO

import pytest
from openpyxl import load_workbook

from app.core.infrastructure import estilos_excel as est
from app.modules.reportes.infrastructure.exportadores import ExportadorReportesArchivos, NOTA_PRODUCTOS
from tests.disenio_excel import verificar_composicion

HOJAS = ["Resumen", "Por día", "Por hora", "Por modalidad", "Por método de pago", "Productos", "Por sede"]
TERRACOTA, ESPRESSO, CREMA = "009C4A1E", "002E1C12", "00FBF3E6"
# hoja -> (columnas de la tabla, columnas de texto largo)
TABLAS = {
    "Por día": (4, ()), "Por hora": (5, ()), "Por modalidad": (4, ()), "Por método de pago": (4, ()),
    "Productos": (4, (0,)), "Por sede": (6, (0,)),
}


def _datos(*, con_sedes=True, dias=6, sede_larga=None):
    por_dia = [
        {"fecha": f"2026-10-{i + 1:02d}", "cantidad": 3 if i % 2 == 0 else 0, "monto": "120.50" if i % 2 == 0 else "0.00"}
        for i in range(dias)
    ]
    total = sum(Decimal(f["monto"]) for f in por_dia)
    datos = {
        "rango": {"desde": "2026-10-01", "hasta": f"2026-10-{dias:02d}"}, "generado_en": "2026-10-31T21:05:00",
        "resumen": {
            "ventas_netas": f"{total:.2f}", "cantidad_ventas": 3 * ((dias + 1) // 2), "ticket_promedio": "40.17",
            "reembolsos": {"monto": "30.00", "cantidad": 1}, "cancelados": {"cantidad": 2},
        },
        "comparacion": {
            "periodo_anterior": {"desde": "2026-09-25", "hasta": "2026-09-30"},
            "ventas_netas": {"actual": f"{total:.2f}", "anterior": "300.00", "variacion_pct": 20.0, "direccion": "sube"},
            "cantidad_ventas": {"actual": 9, "anterior": 12, "variacion_pct": -25.0, "direccion": "baja"},
            "ticket_promedio": {"actual": "40.17", "anterior": "0.00", "variacion_pct": None, "direccion": None},
            "reembolsos": {"actual": "30.00", "anterior": "10.00", "variacion_pct": 200.0, "direccion": "sube"},
            "cancelados": {"actual": 2, "anterior": 4, "variacion_pct": -50.0, "direccion": "baja"},
        },
        "por_dia": por_dia,
        "por_hora": [{"hora": h, "cantidad": 1, "monto": m, "porcentaje": 0.0} for h, m in ((10, "20.00"), (12, "100.00"), (13, "50.00"), (19, "191.50"), (20, "0.00"))],
        "por_modalidad": [
            {"modalidad": "DELIVERY", "cantidad": 3, "monto": "180.75", "porcentaje": 50.0},
            {"modalidad": "RECOJO", "cantidad": 3, "monto": "180.75", "porcentaje": 50.0},
            {"modalidad": "EN_MESA", "cantidad": 0, "monto": "0.00", "porcentaje": 0.0},
        ],
        "por_metodo": [
            {"metodo": "TARJETA", "cantidad": 4, "monto": "200.00", "porcentaje": 55.3},
            {"metodo": "YAPE", "cantidad": 2, "monto": "161.50", "porcentaje": 44.7},
        ],
        "por_producto": [
            {"producto_id": 1, "nombre": "Puca picante", "unidades": 9, "subtotal": "400.00", "porcentaje": 83.3},
            {"producto_id": 2, "nombre": "Chicha morada", "unidades": 5, "subtotal": "80.00", "porcentaje": 16.7},
        ],
    }
    if con_sedes:
        datos["por_sede"] = [
            {"sede_id": 1, "nombre": sede_larga or "Sede Centro", "activa": True, "cantidad": 4, "monto": "241.00", "ticket_promedio": "60.25", "porcentaje": 66.7},
            {"sede_id": 2, "nombre": "Sede Norte", "activa": False, "cantidad": 2, "monto": "120.50", "ticket_promedio": "60.25", "porcentaje": 33.3},
        ]
    return datos


def _libro(datos=None):
    return load_workbook(BytesIO(ExportadorReportesArchivos().exportar(datos or _datos(), "xlsx")))


def _fila(hoja, texto):
    """Celdas de la fila cuya primera celda de la tabla (columna B) vale `texto`, sin el espaciador de la A."""
    return next(f[1:] for f in hoja.iter_rows() if f[1].value == texto)


# ------------------------------------------------------------------ Excel: composición, tamaño y legibilidad
def test_el_xlsx_abre_y_tiene_las_siete_hojas_con_color_de_pestana():
    libro = _libro()
    assert libro.sheetnames == HOJAS
    assert all(hoja.sheet_properties.tabColor.rgb == TERRACOTA for hoja in libro.worksheets)
    assert _libro(_datos(con_sedes=False)).sheetnames == HOJAS[:-1]  # sin alcance global no hay hoja por sede


def test_el_contenido_esta_centrado_desde_la_columna_b_con_la_a_vacia_y_ancha():
    libro = _libro()
    for nombre, (columnas, largas) in TABLAS.items():
        hoja = libro[nombre]
        verificar_composicion(hoja, columnas, largas=largas)
        bloque = sum(hoja.column_dimensions[est.letra(est.COL0 + i)].width for i in range(columnas))
        if nombre == "Por día":
            bloque += est.SEPARACION_GRAFICO + est.unidades_de_cm(22)
        esperado = max(est.ANCHO_ESPACIADOR_MIN, (est.ANCHO_OBJETIVO - bloque) / 2)
        assert hoja.column_dimensions["A"].width == pytest.approx(esperado)
    for nombre in ("Por modalidad", "Por método de pago", "Por hora"):
        assert libro[nombre].column_dimensions["A"].width > 20  # tablas angostas: espaciador generoso
    assert libro["Por modalidad"].column_dimensions[est.letra(est.COL0 + 4)].width == est.ANCHO_ESPACIADOR_DERECHO
    assert est.ANCHO_OBJETIVO == 250


def test_el_resumen_tiene_tarjetas_grandes_de_tres_columnas_y_el_bloque_centrado():
    resumen = _libro()["Resumen"]
    verificar_composicion(resumen, 19, tiene_tabla=False)
    for etiqueta in ("Ventas netas", "Ventas", "Ticket promedio", "Reembolsos", "Cancelados"):
        celda = next(c for f in resumen.iter_rows() for c in f if c.value == etiqueta)
        rango = next(r for r in resumen.merged_cells.ranges if r.min_row == celda.row and r.min_col == celda.column)
        assert rango.max_col - rango.min_col + 1 == 3                                  # 3 columnas base
        assert all(resumen.column_dimensions[est.letra(col)].width == 16 for col in range(rango.min_col, rango.max_col + 1))
        assert [resumen.row_dimensions[celda.row + i].height for i in range(4)] == [26, 46, 28, 24]
        valor = resumen.cell(celda.row + 1, celda.column)
        assert valor.font.size == 22 and valor.font.b
    assert resumen.column_dimensions["A"].width >= est.ANCHO_ESPACIADOR_MIN


def test_los_totales_coinciden_con_las_ventas_netas():
    libro = _libro()
    netas = Decimal(_datos()["resumen"]["ventas_netas"])
    assert Decimal(str(_fila(libro["Por día"], "Total")[2].value)) == netas
    assert Decimal(str(_fila(libro["Por modalidad"], "Total")[2].value)) == netas
    assert Decimal(str(_fila(libro["Por método de pago"], "Total")[2].value)) == netas
    assert Decimal(str(_fila(libro["Por sede"], "Total")[3].value)) == netas
    assert _fila(libro["Por día"], "Total")[1].value == 9
    celda = next(c for f in libro["Resumen"].iter_rows() for c in f if c.value == "Ventas netas")
    assert Decimal(str(libro["Resumen"].cell(celda.row + 1, celda.column).value)) == netas


def test_los_porcentajes_son_numericos_con_formato_de_porcentaje():
    libro = _libro()
    pcts = [c for hoja in libro.worksheets for f in hoja.iter_rows() for c in f if c.number_format == "0.0 %"]
    assert len(pcts) >= 10
    assert all(c.data_type == "n" and isinstance(c.value, (int, float)) and 0 <= c.value <= 1 for c in pcts)
    assert _fila(libro["Por modalidad"], "Delivery")[3].value == pytest.approx(0.5)
    assert _fila(libro["Por sede"], "Sede Centro")[5].value == pytest.approx(0.667)


def test_los_encabezados_los_totales_y_las_filas_alternadas_usan_la_marca():
    libro = _libro()
    for nombre, (columnas, largas) in TABLAS.items():
        hoja = libro[nombre]
        filas = verificar_composicion(hoja, columnas, largas=largas)
        for fila in filas["encabezado"]:
            assert all(hoja.cell(fila, est.COL0 + i).fill.fgColor.rgb == ESPRESSO and hoja.cell(fila, est.COL0 + i).font.color.rgb == "00FFFFFF" for i in range(columnas))
        for fila in filas["total"]:
            assert hoja.cell(fila, est.COL0).fill.fgColor.rgb == "00EBDCC3" and hoja.cell(fila, est.COL0).border.top.style == "medium"
        if nombre != "Por hora":  # en Por hora las horas pico llevan ámbar y se prueban aparte
            rellenos = [hoja.cell(f, est.COL0).fill.fgColor.rgb for f in filas["cuerpo"]][:2]
            assert rellenos == ["00FFFFFF", CREMA], nombre
        assert hoja.auto_filter.ref and hoja.print_options.horizontalCentered
        assert hoja.page_setup.orientation == "landscape" and hoja.page_setup.fitToWidth == 1
        assert hoja.sheet_view.showGridLines is False


def test_ninguna_celda_se_parte_en_dos_lineas_salvo_producto_y_sede():
    libro = _libro()
    productos = libro["Productos"]
    cuerpo = [c for f in productos.iter_rows(min_row=8) for c in f if c.border.left.style and c.fill.fgColor.rgb in ("00FFFFFF", CREMA)]
    assert any(c.alignment.wrap_text for c in cuerpo if c.column == est.COL0)
    assert not any(c.alignment.wrap_text for c in cuerpo if c.column != est.COL0)
    hora = libro["Por hora"]
    assert all(not c.alignment.wrap_text for f in hora.iter_rows(min_row=8) for c in f if c.border.left.style)
    assert len("10:00 a. m.") + 4 <= hora.column_dimensions["B"].width


def test_el_ancho_de_las_columnas_cubre_el_encabezado_con_holgura_para_el_filtro_y_los_valores():
    datos = _datos(sede_larga="Sede Experimental de Altura de la Ciudad Universitaria")
    hoja = _libro(datos)["Por sede"]
    ancho = lambda i: hoja.column_dimensions[est.letra(est.COL0 + i)].width
    assert ancho(4) >= len("Ticket promedio") + 6          # 21: el botón del filtro no tapa el título
    assert ancho(0) == est.ANCHO_COLUMNA_MAX                 # el nombre largo llega al máximo y ajusta el texto
    assert all(est.ANCHO_COLUMNA_MIN <= ancho(i) <= est.ANCHO_COLUMNA_MAX for i in range(6))


def test_formatos_peruanos_filtros_paneles_y_nota_de_productos():
    libro = _libro()
    dia = libro["Por día"]
    cab = verificar_composicion(dia, 4, largas=())["encabezado"][0]
    primera = dia.cell(cab + 1, est.COL0)
    assert primera.number_format == "dd/mm/yyyy" and primera.value.isoformat().startswith("2026-10-01")
    assert dia.cell(cab + 1, est.COL0 + 2).number_format == '"S/" #,##0.00' and dia.cell(cab + 1, est.COL0 + 1).number_format == "#,##0"
    assert dia.auto_filter.ref.startswith(f"B{cab}:E") and dia.freeze_panes == f"A{cab + 1}"
    productos = libro["Productos"]
    nota = next(c for f in productos.iter_rows() for c in f if c.value == NOTA_PRODUCTOS)
    assert nota.font.size == est.T_NOTA and nota.font.i and nota.coordinate in productos.merged_cells


def test_resumen_con_variaciones_con_flecha_y_color_segun_convenga():
    resumen = _libro()["Resumen"]

    def tarjeta(etiqueta):
        celda = next(c for f in resumen.iter_rows() for c in f if c.value == etiqueta)
        return [resumen.cell(celda.row + i, celda.column) for i in range(4)]

    netas, ventas, ticket, reembolsos, cancelados = (tarjeta(e) for e in ("Ventas netas", "Ventas", "Ticket promedio", "Reembolsos", "Cancelados"))
    assert netas[1].font.size == 22 and netas[1].font.b and netas[1].number_format == '"S/" #,##0.00'
    assert netas[2].value.startswith("▲") and netas[2].font.color.rgb == "002F6B4F"          # subir ventas: mejora (verde)
    assert ventas[2].value.startswith("▼") and ventas[2].font.color.rgb == "00A03A2A"        # bajar ventas: empeora (rojo)
    assert reembolsos[2].value.startswith("▲") and reembolsos[2].font.color.rgb == "00A03A2A"  # subir reembolsos: malo
    assert cancelados[2].value.startswith("▼") and cancelados[2].font.color.rgb == "002F6B4F"  # bajar cancelados: bueno
    assert ticket[2].value == "Sin datos previos"
    assert netas[3].value == "Periodo anterior: S/ 300.00"
    assert netas[0].border.top.style == "medium" and netas[3].border.bottom.style == "medium"


def test_la_hora_pico_se_resalta_en_ambar_con_etiqueta():
    hoja = _libro()["Por hora"]
    filas = {f[1].value: f[1:] for f in hoja.iter_rows() if f[1].value in ("10:00 a. m.", "12:00 p. m.", "1:00 p. m.", "7:00 p. m.")}
    assert filas["7:00 p. m."][4].value == "Hora pico" and filas["7:00 p. m."][0].fill.fgColor.rgb == "00FBE3A6"
    assert filas["12:00 p. m."][4].value == "Hora pico" and filas["1:00 p. m."][4].value == "Hora pico"
    assert not filas["10:00 a. m."][4].value  # sin ser de las 3 mayores: no es hora pico


# ------------------------------------------------------------------ Excel: gráfico
def test_la_hoja_por_dia_trae_el_grafico_a_la_derecha_de_la_tabla_dentro_del_bloque():
    contenido = BytesIO(ExportadorReportesArchivos().exportar(_datos(), "xlsx"))
    with zipfile.ZipFile(contenido) as zf:
        graficos = [n for n in zf.namelist() if n.startswith("xl/charts/chart")]
        assert len(graficos) == 1
        xml = zf.read(graficos[0]).decode("utf-8")
        dibujo = zf.read("xl/drawings/drawing1.xml").decode("utf-8")
    assert "<barChart>" in xml and 'val="col"' in xml
    assert "Ventas netas por día" in xml and "Ventas netas (S/)" in xml and "Fecha" in xml and "9C4A1E" in xml
    assert 'cx="7920000"' in dibujo and 'cy="4320000"' in dibujo  # 22 × 12 cm
    hoja = _libro()["Por día"]
    assert len(hoja._charts) == 1
    ancla = hoja._charts[0].anchor._from
    ultima_tabla = est.COL0 + 4 - 1                                    # columna E
    assert ancla.col == ultima_tabla + 1                               # base 0: la G, tras la columna vacía de separación (F)
    assert hoja.column_dimensions[est.letra(ultima_tabla + 1)].width == est.SEPARACION_GRAFICO
    cab = verificar_composicion(hoja, 4)["encabezado"][0]
    assert ancla.row == cab - 1                                        # a la altura del encabezado de la tabla


def test_si_el_bloque_supera_el_ancho_objetivo_el_grafico_va_debajo_y_centrado(monkeypatch):
    monkeypatch.setattr(est, "ANCHO_OBJETIVO", 120)
    hoja = _libro()["Por día"]
    ancla = hoja._charts[0].anchor
    ultima = max(f[0].row for f in hoja.iter_rows() if f[1].value == "Total")
    assert ancla._from.col == est.COL0 - 1 and ancla._from.row >= ultima    # debajo de la tabla, desde la columna B
    ancho_tabla = est.ancho_px(sum(hoja.column_dimensions[est.letra(est.COL0 + i)].width for i in range(4))) * 9525
    assert 0 <= ancla._from.colOff and ancla.ext.width <= ancho_tabla      # nunca más ancho que la tabla


def test_una_exportacion_sin_ventas_no_rompe_el_libro():
    datos = _datos(dias=2)
    datos["por_dia"] = [{"fecha": "2026-10-01", "cantidad": 0, "monto": "0.00"}, {"fecha": "2026-10-02", "cantidad": 0, "monto": "0.00"}]
    datos["por_hora"], datos["por_producto"], datos["por_metodo"] = [], [], []
    datos["resumen"].update(ventas_netas="0.00", cantidad_ventas=0)
    libro = _libro(datos)
    assert libro.sheetnames == HOJAS
    assert "Sin datos en el periodo." in [c.value for f in libro["Por hora"].iter_rows() for c in f]


# ------------------------------------------------------------------ PDF
def _paginas(pdf: bytes) -> int:
    return len(re.findall(rb"/Type /Page\b(?!s)", pdf))


def test_el_pdf_trae_encabezado_en_todas_las_paginas_y_pie_con_numeracion():
    datos = _datos(dias=31)
    datos["por_producto"] = [{"producto_id": i, "nombre": f"Producto {i:03d}", "unidades": 60 - i % 50, "subtotal": "100.00", "porcentaje": 0.5} for i in range(150)]
    pdf = ExportadorReportesArchivos().exportar(datos, "pdf")
    n = _paginas(pdf)
    assert n >= 3
    assert pdf.count("Raíz Andina · Reporte de ventas".encode("latin-1")) == n
    assert pdf.count(b"Rango: 01/10/2026 al 31/10/2026") == n
    for pagina in range(1, n + 1):
        # fpdf2 sustituye el total de páginas como un fragmento de texto aparte: «Página 1 de » + «8».
        assert re.search(rb"gina %d de \) Tj \(%d\) Tj" % (pagina, n), pdf), pagina
    assert pdf.count("Generado: 31/10/2026 9:05 p. m.".encode("latin-1")) == n


def test_ninguna_fila_de_cuerpo_del_pdf_usa_terracota_y_todas_alternan_blanco_y_crema():
    """Regresión: tras el gráfico, el relleno terracota del documento se filtraba a las filas impares de las tablas."""
    pdf = ExportadorReportesArchivos().exportar(_datos(dias=31), "pdf").decode("latin-1")
    color, rellenos = None, {}
    for fondo, operacion in re.findall(r"([\d.]+ [\d.]+ [\d.]+) rg|(re (?:f|B|S|b)\b)", pdf):
        if fondo:
            color = fondo
        elif operacion == "re B":          # celda de tabla rellena y con borde
            rellenos[color] = rellenos.get(color, 0) + 1
    terracota = "0.6118 0.2902 0.1176"
    assert terracota not in rellenos                                   # solo la banda y las barras (re f) usan terracota
    assert "1 1 1" in rellenos and "0.9843 0.9529 0.902" in rellenos    # blanco y crema alternados
    assert set(rellenos) <= {"1 1 1", "0.9843 0.9529 0.902", "0.1804 0.1098 0.0706", "0.9216 0.8627 0.7647"}  # + encabezado y total
    assert "Puca picante" in pdf and "Chicha morada" in pdf


def test_ventas_por_dia_solo_lista_dias_con_ventas_y_cuenta_los_demas():
    pdf = ExportadorReportesArchivos().exportar(_datos(dias=6), "pdf")
    assert "3 días sin ventas en el rango.".encode("latin-1") in pdf
    assert b"01/10/2026" in pdf and b"03/10/2026" in pdf and b"05/10/2026" in pdf
    assert b"02/10/2026" not in pdf and b"04/10/2026" not in pdf  # días sin ventas: no se listan
    assert "Ventas netas por día".encode("latin-1") in pdf        # gráfico de barras simple


def test_el_pdf_con_pocos_datos_fluye_en_pocas_paginas_sin_hojas_a_medio_llenar():
    assert _paginas(ExportadorReportesArchivos().exportar(_datos(), "pdf")) <= 2


def test_la_nota_de_productos_esta_en_el_pdf_y_la_sede_larga_no_se_pisa_con_activa():
    larga = "Sede Experimental de Altura Sobre el Nivel del Mar Ciudad Universitaria Ayacucho"
    pdf = ExportadorReportesArchivos().exportar(_datos(sede_larga=larga), "pdf")
    assert b"Los productos se muestran a precio de lista" in pdf and b"descuentos de cupones" in pdf
    assert larga.encode("latin-1") not in pdf   # el nombre largo se parte en líneas dentro de su columna
    assert b"Sede Experimental" in pdf and b"Ayacucho" in pdf
    assert b"Activa" in pdf and "Comparativo por sede".encode("latin-1") in pdf


def test_el_pdf_sin_alcance_global_omite_el_comparativo_por_sede():
    pdf = ExportadorReportesArchivos().exportar(_datos(con_sedes=False), "pdf")
    assert b"Comparativo por sede" not in pdf


# ------------------------------------------------------------------ zoom automático de hojas anchas
def _hoja_con_bloque(caracteres: int, columnas: int = 10):
    from openpyxl import Workbook

    hoja = Workbook().active
    est.preparar_hoja(hoja, "Prueba", ["Rango: x"], columnas)
    ancho = caracteres / columnas
    for i in range(columnas):
        hoja.column_dimensions[est.letra(est.COL0 + i)].width = ancho
    est.centrar_bloque(hoja, caracteres, est.COL0 + columnas)
    return hoja


def test_un_bloque_de_307_caracteres_reduce_el_zoom_y_cabe_sin_desplazamiento():
    hoja = _hoja_con_bloque(307)
    zoom = hoja.sheet_view.zoomScale
    assert 70 <= zoom < 100 and zoom == 81                      # floor(250 / 307 × 100)
    assert 307 * zoom / 100 <= est.ANCHO_OBJETIVO               # ancho efectivo
    assert hoja.sheet_view.zoomScaleNormal == zoom
    assert hoja.column_dimensions["A"].width >= est.ANCHO_ESPACIADOR_MIN


def test_un_bloque_de_200_caracteres_queda_en_zoom_100_y_el_espaciador_usa_el_ancho_efectivo():
    hoja = _hoja_con_bloque(200)
    assert hoja.sheet_view.zoomScale == 100
    assert hoja.column_dimensions["A"].width == pytest.approx((est.ANCHO_OBJETIVO - 200) / 2)


def test_el_zoom_nunca_baja_de_70_y_el_espaciador_se_calcula_con_el_ancho_efectivo():
    assert est.zoom_para(250) == 100 and est.zoom_para(251) == 99 and est.zoom_para(1000) == 70
    hoja = _hoja_con_bloque(280)                                 # zoom 89: efectivo 249.2
    zoom = hoja.sheet_view.zoomScale
    assert zoom == 89
    assert hoja.column_dimensions["A"].width == pytest.approx(max(3, (250 - 280 * zoom / 100) / 2 * 100 / zoom))


def test_el_resumen_de_reportes_cabe_en_el_objetivo_con_zoom_100():
    resumen = _libro()["Resumen"]
    assert resumen.sheet_view.zoomScale == 100
    assert sum(resumen.column_dimensions[est.letra(est.COL0 + i)].width for i in range(19)) <= est.ANCHO_OBJETIVO


# ------------------------------------------------------------------ PDF: escala y área del gráfico
@pytest.mark.parametrize("maximo, minimo_tope, tope_esperado", [
    ("1432", 1432, 1500), ("208", 208, 250), ("57", 57, 60), ("1000", 1000, 1000), ("0.5", 0.5, 2),
])
def test_el_tope_del_eje_cubre_siempre_el_maximo_con_numeros_redondos(maximo, minimo_tope, tope_esperado):
    from app.modules.reportes.infrastructure.exportadores import _escala_pdf

    paso, tope = _escala_pdf(Decimal(maximo))
    assert tope >= Decimal(maximo) and tope == tope_esperado
    assert 2 <= tope / paso <= 4                                 # 3 a 5 marcas con el cero, equidistantes
    for valor in range(1, 3000, 7):                              # barrido: nunca queda por debajo del máximo
        assert _escala_pdf(Decimal(valor))[1] >= valor


def _barras_del_grafico(monkeypatch, maximo: str):
    from app.modules.reportes.infrastructure import exportadores as exp

    barras = []
    original = exp._PDF.rect
    monkeypatch.setattr(exp._PDF, "rect", lambda self, x, y, w, h, style="": (barras.append((y, h, style)), original(self, x, y, w, h, style=style))[1])
    datos = _datos(dias=6)
    datos["por_dia"] = [{"fecha": f"2026-10-{i + 1:02d}", "cantidad": 1, "monto": maximo if i == 2 else "10.00"} for i in range(6)]
    ExportadorReportesArchivos().exportar(datos, "pdf")
    return [b for b in barras if b[2] == "F" and b[1] < 60 and b[1] != 15]   # descarta la banda del encabezado


@pytest.mark.parametrize("maximo", ["1432.00", "57.00", "208.00"])
def test_ninguna_barra_del_pdf_supera_el_area_del_grafico(monkeypatch, maximo):
    from app.modules.reportes.infrastructure.exportadores import ALTO_GRAFICO_PDF

    barras = _barras_del_grafico(monkeypatch, maximo)
    assert barras and max(h for _y, h, _s in barras) <= ALTO_GRAFICO_PDF + 1e-6
    base = {round(y + h, 3) for y, h, _s in barras}
    assert len(base) == 1                                        # todas apoyadas en la misma línea base


def test_el_grafico_del_pdf_con_cero_ventas_no_falla_y_se_omite():
    datos = _datos(dias=3)
    datos["por_dia"] = [{"fecha": f"2026-10-0{i + 1}", "cantidad": 0, "monto": "0.00"} for i in range(3)]
    datos["resumen"].update(ventas_netas="0.00", cantidad_ventas=0)
    pdf = ExportadorReportesArchivos().exportar(datos, "pdf")
    assert pdf.startswith(b"%PDF") and "Ventas netas por día".encode("latin-1") not in pdf.replace(b"Ventas por d", b"")


def test_el_grafico_con_poco_espacio_pasa_a_la_pagina_siguiente_junto_con_su_titulo(monkeypatch):
    from app.modules.reportes.infrastructure import exportadores as exp

    paginas_titulo = []
    original = exp._PDF.cell
    def cell(self, *args, **kwargs):
        if args and len(args) > 2 and args[2] == "Ventas netas por día":
            paginas_titulo.append((self.page, self.get_y()))
        return original(self, *args, **kwargs)
    monkeypatch.setattr(exp._PDF, "cell", cell)
    datos = _datos(dias=6)
    datos["por_sede"] = datos["por_sede"] * 12                   # tabla larga previa: el gráfico cae cerca del pie
    ExportadorReportesArchivos().exportar(datos, "pdf")
    (pagina, y), = paginas_titulo
    assert y + 8 + 2 + exp.ALTO_GRAFICO_PDF + 8 <= 297 - 16     # el bloque completo cabe sobre el margen inferior
