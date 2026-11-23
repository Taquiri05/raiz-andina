"""HU-50: los adaptadores presentan datos D1, sin fórmulas de hoja de cálculo."""
from io import BytesIO

from openpyxl import load_workbook

from app.modules.reportes.infrastructure.exportadores import ExportadorReportesArchivos, texto_seguro_excel


def _datos():
    return {
        "rango": {"desde": "2026-10-01", "hasta": "2026-10-31"},
        "resumen": {
            "ventas_netas": "18392.00", "cantidad_ventas": 1001, "ticket_promedio": "18.37",
            "reembolsos": {"monto": "1200.00", "cantidad": 2}, "cancelados": {"cantidad": 0},
        },
        "por_dia": [{"fecha": "2026-10-01", "cantidad": 500, "monto": "10000.00"}, {"fecha": "2026-10-02", "cantidad": 501, "monto": "8392.00"}],
        "por_metodo": [{"metodo": "=TARJETA", "cantidad": 1001, "monto": "18392.00"}],
        "por_producto": [{"nombre": "+Producto", "unidades": 1001, "subtotal": "18392.00"}],
        "por_sede": [{"nombre": "@Central", "activa": True, "cantidad": 1001, "monto": "18392.00"}],
    }


def test_texto_seguro_excel_escapa_inicios_de_formula():
    assert [texto_seguro_excel(valor) for valor in ("=x", "+x", "-x", "@x", "normal")] == ["'=x", "'+x", "'-x", "'@x", "normal"]


def _valor_de_tarjeta(hoja, etiqueta):
    """El valor grande de una tarjeta del Resumen está justo debajo de su etiqueta."""
    celda = next(c for fila in hoja.iter_rows() for c in fila if c.value == etiqueta)
    return hoja.cell(celda.row + 1, celda.column)


def test_excel_y_pdf_representan_el_resumen_sin_formulas_y_con_numeros_formateados():
    exportador = ExportadorReportesArchivos()
    excel = exportador.exportar(_datos(), "xlsx")
    libro = load_workbook(BytesIO(excel), data_only=False)
    valores = [c.value for hoja in libro.worksheets for fila in hoja.iter_rows() for c in fila]
    assert "'=TARJETA" in valores and "'+Producto" in valores and "'@Central" in valores
    resumen = libro["Resumen"]
    for nombre in ("Ventas netas", "Ticket promedio", "Reembolsos"):
        celda = _valor_de_tarjeta(resumen, nombre)
        assert celda.data_type == "n" and celda.number_format == '"S/" #,##0.00'
    assert _valor_de_tarjeta(resumen, "Ventas").number_format == "#,##0"
    dias = libro["Por día"]
    fila_total = next(f for f in dias.iter_rows() if f[1].value == "Total")  # la columna A es el espaciador
    assert fila_total[3].value == _valor_de_tarjeta(resumen, "Ventas netas").value

    pdf = exportador.exportar(_datos(), "pdf")
    assert pdf.startswith(b"%PDF") and b"Reporte de ventas" in pdf
    assert b"S/ 18,392.00" in pdf and b"1,001" in pdf
