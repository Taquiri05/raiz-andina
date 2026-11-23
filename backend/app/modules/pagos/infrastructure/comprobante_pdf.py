"""PDF del comprobante con fpdf2 (Python puro): se genera al pedirlo, nunca se guarda en disco."""
from fpdf import FPDF

from app.core.domain.tiempo import formatear_fecha_hora_12h

from app.modules.pagos.domain.comprobante import (
    LEYENDA_PENDIENTE_DEVOLUCION,
    LEYENDA_REEMBOLSADO,
    Comprobante,
    texto_seguro_latin1 as t,
)


def _soles(valor) -> str:
    return f"S/ {valor:.2f}"


class GeneradorPdfFpdf:
    """Las fuentes base (Helvetica) cubren Latin-1: tildes, ñ y «S/» se imprimen sin fuente externa."""

    def __init__(self, comprimir: bool = True) -> None:
        self._comprimir = comprimir

    def generar(self, comprobante: Comprobante) -> bytes:
        pdf = FPDF(format="A4")
        pdf.set_compression(self._comprimir)
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.set_title(t(f"Constancia de pago {comprobante.numero}"))
        pdf.set_author("Raíz Andina")
        pdf.add_page()
        ancho = pdf.w - pdf.l_margin - pdf.r_margin

        pdf.set_font("Helvetica", "B", 18)
        pdf.cell(0, 10, t("Raíz Andina"), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "B", 13)
        pdf.cell(0, 8, t("Constancia de pago"), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", size=10)
        pdf.cell(0, 6, t(f"N.º {comprobante.numero}"), new_x="LMARGIN", new_y="NEXT")
        if comprobante.reembolsado:
            pdf.set_font("Helvetica", "B", 16)
            pdf.set_text_color(180, 0, 0)
            pdf.cell(0, 10, LEYENDA_REEMBOLSADO, new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", size=10)
            if comprobante.fecha_reembolso:
                pdf.cell(0, 6, t(f"Fecha de reembolso: {formatear_fecha_hora_12h(comprobante.fecha_reembolso)}"),
                         new_x="LMARGIN", new_y="NEXT")
            pdf.set_text_color(0, 0, 0)
        if comprobante.pendiente_devolucion:
            pdf.set_font("Helvetica", "B", 11)
            pdf.set_text_color(180, 0, 0)
            pdf.cell(0, 8, t(LEYENDA_PENDIENTE_DEVOLUCION), new_x="LMARGIN", new_y="NEXT")
            pdf.set_text_color(0, 0, 0)
        pdf.ln(3)

        for etiqueta, valor in (
            ("Fecha de pago", formatear_fecha_hora_12h(comprobante.fecha_pago)),
            ("Sede", comprobante.sede_nombre),
            ("Dirección", comprobante.sede_direccion),
            ("Pedido", comprobante.pedido_codigo),
            ("Modalidad", comprobante.modalidad),
            ("Método de pago", comprobante.metodo_pago),
        ):
            pdf.set_font("Helvetica", "B", 10)
            pdf.cell(38, 6, t(etiqueta + ":"))
            pdf.set_font("Helvetica", size=10)
            pdf.multi_cell(ancho - 38, 6, t(str(valor)), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(4)

        columnas = (ancho - 70, 20, 25, 25)
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_fill_color(235, 235, 235)
        for titulo, w, alinear in zip(("Producto", "Cant.", "P. unit.", "Subtotal"), columnas, ("L", "C", "R", "R")):
            pdf.cell(w, 7, t(titulo), border=1, align=alinear, fill=True)
        pdf.ln()
        pdf.set_font("Helvetica", size=10)
        for linea in comprobante.lineas:
            nombre = t(linea.producto)
            pdf.cell(columnas[0], 7, nombre[:60], border=1)
            pdf.cell(columnas[1], 7, str(linea.cantidad), border=1, align="C")
            pdf.cell(columnas[2], 7, _soles(linea.precio_unitario), border=1, align="R")
            pdf.cell(columnas[3], 7, _soles(linea.subtotal), border=1, align="R")
            pdf.ln()
        pdf.ln(3)

        def fila(etiqueta: str, valor, negrita: bool = False) -> None:
            pdf.set_font("Helvetica", "B" if negrita else "", 10)
            pdf.cell(ancho - 40, 6, t(etiqueta), align="R")
            pdf.cell(40, 6, _soles(valor), align="R", new_x="LMARGIN", new_y="NEXT")

        fila("Subtotal:", comprobante.subtotal)
        if comprobante.descuento:
            fila("Descuento:", -comprobante.descuento)
        if comprobante.costo_delivery:
            fila("Delivery:", comprobante.costo_delivery)
        fila("Total:", comprobante.total, negrita=True)

        pdf.ln(8)
        pdf.set_font("Helvetica", "I", 8)
        pdf.multi_cell(0, 4, t(comprobante.leyenda), new_x="LMARGIN", new_y="NEXT")
        return bytes(pdf.output())
