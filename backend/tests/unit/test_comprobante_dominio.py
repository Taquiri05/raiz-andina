"""Comprobante digital de pago (HU-29): número, contenido, estados, correo y PDF. Sin Flask ni base de datos."""
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.core.domain import InvariantViolation
from app.modules.pagos.domain.comprobante import (
    LEYENDA_CONSTANCIA,
    Comprobante,
    ErrorComprobante,
    construir_comprobante,
    mensaje_correo,
    numero_comprobante,
    texto_seguro_latin1,
)
from app.modules.pagos.infrastructure.comprobante_pdf import GeneradorPdfFpdf


def datos(**cambios):
    base = {
        "numero": "RA-2026-00000123",
        "estado": "CONFIRMADO",
        "metodo": "TARJETA",
        "fecha_pago": datetime(2026, 11, 8, 14, 30),
        "fecha_reembolso": None,
        "pedido_codigo": "RA-ABC1234",
        "modalidad": "DELIVERY",
        "sede_nombre": "Raíz Andina Sede Ñandú",
        "sede_direccion": "Jr. Lima 123, Ayacucho",
        "subtotal": "70.00",
        "descuento": "5.00",
        "costo_delivery": "4.50",
        "total": "69.50",
        "lineas": [
            {"nombre_producto": "Pollo a la brasa ¼", "cantidad": 2, "precio_unitario": "25.00"},
            {"nombre_producto": "Chicha morada", "cantidad": 4, "precio_unitario": "5.00"},
        ],
    }
    base.update(cambios)
    return base


class TestNumero:
    def test_formato_y_largo(self):
        numero = numero_comprobante(123, datetime(2026, 11, 8, 12, 0))
        assert numero == "RA-2026-00000123"
        assert len(numero) == 16 <= 20

    def test_el_maximo_cabe_en_la_columna(self):
        assert len(numero_comprobante(99_999_999, datetime(2026, 1, 1))) <= 20

    def test_es_determinista(self):
        a = numero_comprobante(7, datetime(2026, 5, 1))
        assert a == numero_comprobante(7, datetime(2026, 5, 1, 23, 59))

    def test_el_anio_sale_de_la_hora_de_lima_en_la_frontera_de_fin_de_anio(self):
        # 2027-01-01 03:00 UTC son las 22:00 del 31/12/2026 en Lima.
        utc = datetime(2027, 1, 1, 3, 0, tzinfo=timezone.utc)
        assert numero_comprobante(1, utc).startswith("RA-2026-")
        # Hora de pared de Lima naïve (convención de las columnas): se respeta tal cual.
        assert numero_comprobante(1, datetime(2026, 12, 31, 23, 59, 59)).startswith("RA-2026-")
        assert numero_comprobante(1, datetime(2027, 1, 1, 0, 0, 0)).startswith("RA-2027-")

    @pytest.mark.parametrize("pago_id", [0, -1, 100_000_000])
    def test_id_invalido(self, pago_id):
        with pytest.raises(InvariantViolation):
            numero_comprobante(pago_id, datetime(2026, 1, 1))

    def test_sin_fecha_no_se_numera(self):
        with pytest.raises(InvariantViolation):
            numero_comprobante(1, None)


class TestContenido:
    def test_lineas_descuentos_delivery_total_y_leyenda(self):
        c = construir_comprobante(datos())
        assert [(l.producto, l.cantidad, l.precio_unitario, l.subtotal) for l in c.lineas] == [
            ("Pollo a la brasa ¼", 2, Decimal("25.00"), Decimal("50.00")),
            ("Chicha morada", 4, Decimal("5.00"), Decimal("20.00")),
        ]
        d = c.a_dict()
        assert d["subtotal"] == 70.0 and d["descuento"] == 5.0 and d["costo_delivery"] == 4.5 and d["total"] == 69.5
        assert d["leyenda"] == LEYENDA_CONSTANCIA and "SUNAT" in d["leyenda"]
        assert d["sede"] == {"nombre": "Raíz Andina Sede Ñandú", "direccion": "Jr. Lima 123, Ayacucho"}
        assert d["modalidad"] == "Delivery" and d["metodo_pago"] == "Tarjeta"
        assert d["estado"] == "CONFIRMADO" and d["reembolsado"] is False and d["etiqueta_reembolso"] is None
        assert c.nombre_archivo() == "comprobante-RA-2026-00000123.pdf"

    def test_estado_reembolsado_con_fecha(self):
        c = construir_comprobante(datos(estado="REEMBOLSADO", fecha_reembolso=datetime(2026, 11, 9, 9, 0)))
        d = c.a_dict()
        assert c.reembolsado and d["etiqueta_reembolso"] == "REEMBOLSADO"
        assert d["fecha_reembolso"] == "2026-11-09T09:00:00"

    @pytest.mark.parametrize("estado", ["PENDIENTE", "FALLIDO"])
    def test_pagos_no_confirmados_no_tienen_comprobante(self, estado):
        with pytest.raises(ErrorComprobante) as error:
            construir_comprobante(datos(estado=estado))
        assert error.value.status_code == 404

    def test_sin_numero_no_hay_comprobante(self):
        with pytest.raises(ErrorComprobante):
            construir_comprobante(datos(numero=None))

    def test_mensaje_de_correo_en_espanol(self):
        asunto, cuerpo = mensaje_correo(construir_comprobante(datos()))
        assert "RA-2026-00000123" in asunto and "Raíz Andina" in asunto
        assert "Raíz Andina Sede Ñandú" in cuerpo and "S/ 69.50" in cuerpo and LEYENDA_CONSTANCIA in cuerpo
        assert "pagado el 08/11/2026, 2:30 p. m." in cuerpo


class TestPdf:
    def _comprobante(self, **cambios) -> Comprobante:
        return construir_comprobante(datos(**cambios))

    def test_empieza_con_pdf_y_no_esta_vacio(self):
        contenido = GeneradorPdfFpdf().generar(self._comprobante())
        assert contenido.startswith(b"%PDF") and len(contenido) > 1000

    def test_imprime_tildes_enie_y_soles(self):
        # Sin compresión los textos Latin-1 quedan visibles en el contenido del PDF.
        contenido = GeneradorPdfFpdf(comprimir=False).generar(self._comprobante())
        for texto in ("Raíz Andina", "Dirección", "Método de pago", "Ñandú", "S/ 69.50", "N.º RA-2026-00000123", "08/11/2026, 2:30 p. m."):
            assert texto.encode("latin-1") in contenido, texto

    def test_reembolsado_muestra_el_sello_y_la_fecha(self):
        c = self._comprobante(estado="REEMBOLSADO", fecha_reembolso=datetime(2026, 11, 9, 9, 0))
        contenido = GeneradorPdfFpdf(comprimir=False).generar(c)
        assert b"REEMBOLSADO" in contenido and b"09/11/2026, 9:00 a. m." in contenido

    def test_caracteres_fuera_de_latin1_no_rompen_el_pdf(self):
        c = self._comprobante(lineas=[{"nombre_producto": "Té – “especial” 鶏", "cantidad": 1, "precio_unitario": "3"}])
        assert GeneradorPdfFpdf().generar(c).startswith(b"%PDF")

    def test_texto_seguro(self):
        assert texto_seguro_latin1("a – b “c” ñ") == 'a - b "c" ñ'


def test_mensaje_reembolso_confirma_monto_pedido_y_estado():
    from app.modules.pagos.domain.comprobante import mensaje_reembolso

    comprobante = construir_comprobante(
        datos(estado="REEMBOLSADO", fecha_reembolso=datetime(2026, 11, 9, 9, 5))
    )
    asunto, cuerpo = mensaje_reembolso(comprobante)
    assert "RA-ABC1234" in asunto and "Reembolso" in asunto
    assert "S/ 69.50" in cuerpo and "RA-2026-00000123" in cuerpo and "REEMBOLSADO" in cuerpo
    assert "9:05" in cuerpo  # fecha en formato de 12 horas
