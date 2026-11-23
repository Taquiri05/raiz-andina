"""Mejoras del dashboard de ventas: comparación con el periodo anterior, hora, modalidad, sede y porcentajes."""
from datetime import datetime
from decimal import Decimal
from io import BytesIO
from zoneinfo import ZoneInfo

import pytest
from openpyxl import load_workbook

from app.modules.reportes.application.service import ServicioReportes
from app.modules.reportes.domain.ventas import ErrorRangoVentas, FilaConsultaVentas
from app.modules.reportes.infrastructure.exportadores import (
    ExportadorReportesArchivos,
    fecha_peru,
    hora_12,
)

LIMA = ZoneInfo("America/Lima")
HOY = datetime(2026, 11, 10, 21, 30, tzinfo=LIMA)


class Reloj:
    def now(self):
        return HOY


class Repo:
    def __init__(self, filas):
        self.filas = list(filas)
        self.rangos = []

    def filas_ventas(self, rango, sede_id):
        self.rangos.append((rango.desde.isoformat(), rango.hasta.isoformat(), sede_id))
        return self.filas


def fila(
    pedido_id, monto, confirmado, *, sede_id=1, modalidad="RECOJO", metodo="TARJETA", estado_pago="CONFIRMADO",
    estado_pedido="ENTREGADO", reembolsado=None, nombre="Puca", cantidad=1,
):
    convertir = lambda v: datetime.fromisoformat(v) if v else None
    return FilaConsultaVentas(
        pedido_id=pedido_id, pedido_estado=estado_pedido,
        pedido_estado_cambiado_at=datetime.fromisoformat(confirmado), sede_id=sede_id,
        sede_nombre=f"Sede {sede_id}", sede_activa=True, pago_id=pedido_id, pago_estado=estado_pago,
        pago_metodo=metodo, pago_monto=Decimal(monto), pago_confirmado_at=convertir(confirmado),
        pago_reembolsado_at=convertir(reembolsado), pago_por_devolver_alertado_at=None, detalle_id=pedido_id,
        producto_id=pedido_id, producto_nombre=nombre, producto_cantidad=cantidad,
        producto_precio_unitario=Decimal(monto) / cantidad, pedido_modalidad=modalidad,
    )


def consultar(filas, desde="2026-11-06", hasta="2026-11-10", **kwargs):
    return ServicioReportes(Repo(filas), Reloj()).obtener_dashboard_ventas(
        desde=desde, hasta=hasta, sede_id=kwargs.pop("sede_id", None), incluir_sedes=kwargs.pop("incluir_sedes", True),
        **kwargs,
    )


# ---------------------------------------------------------------- comparación
def test_la_comparacion_usa_el_periodo_anterior_de_igual_duracion_y_una_sola_consulta():
    repo = Repo([])
    ServicioReportes(repo, Reloj()).obtener_dashboard_ventas("2026-11-06", "2026-11-10", None, True)
    # 5 días actuales + 5 anteriores: una consulta que cubre del 01 al 10.
    assert repo.rangos == [("2026-11-01", "2026-11-10", None)]
    datos = consultar([])
    assert datos["comparacion"]["periodo_anterior"] == {"desde": "2026-11-01", "hasta": "2026-11-05"}


def test_la_variacion_sube_baja_o_queda_igual():
    filas = [
        fila(1, "100.00", "2026-11-02T10:00:00"),           # anterior: 100
        fila(2, "150.00", "2026-11-07T10:00:00"),           # actual: 150 -> +50 %
        fila(3, "30.00", "2026-11-03T10:00:00", estado_pedido="CANCELADO", estado_pago="CONFIRMADO"),
    ]
    c = consultar(filas)["comparacion"]
    assert c["ventas_netas"] == {"actual": "150.00", "anterior": "100.00", "variacion_pct": 50.0, "direccion": "sube"}
    assert c["cantidad_ventas"]["variacion_pct"] == 0.0 and c["cantidad_ventas"]["direccion"] == "igual"
    baja = consultar([fila(1, "200.00", "2026-11-02T10:00:00"), fila(2, "150.00", "2026-11-07T10:00:00")])["comparacion"]
    assert baja["ventas_netas"]["variacion_pct"] == -25.0 and baja["ventas_netas"]["direccion"] == "baja"


def test_con_el_periodo_anterior_en_cero_no_hay_porcentaje():
    c = consultar([fila(1, "80.00", "2026-11-07T10:00:00")])["comparacion"]
    assert c["ventas_netas"] == {"actual": "80.00", "anterior": "0.00", "variacion_pct": None, "direccion": None}
    assert c["ticket_promedio"]["variacion_pct"] is None and c["cancelados"]["variacion_pct"] is None
    vacio = consultar([])["comparacion"]
    assert vacio["ventas_netas"]["variacion_pct"] is None


def test_reembolsos_y_cancelados_se_comparan_sin_restar_de_las_ventas():
    filas = [
        fila(1, "100.00", "2026-11-07T10:00:00"),
        fila(2, "40.00", "2026-11-07T11:00:00", estado_pago="REEMBOLSADO", reembolsado="2026-11-08T09:00:00"),
        fila(3, "25.00", "2026-11-03T09:00:00", estado_pago="REEMBOLSADO", reembolsado="2026-11-04T09:00:00"),
        fila(4, "10.00", "2026-11-08T12:00:00", estado_pedido="CANCELADO"),
    ]
    datos = consultar(filas)
    assert datos["resumen"]["ventas_netas"] == "100.00"  # los reembolsos y cancelados no restan
    c = datos["comparacion"]
    assert c["reembolsos"]["actual"] == "40.00" and c["reembolsos"]["anterior"] == "25.00"
    assert c["reembolsos"]["variacion_pct"] == 60.0
    assert c["cancelados"]["actual"] == 1 and c["cancelados"]["anterior"] == 0


# ------------------------------------------------- distribuciones y totales
FILAS_MIXTAS = [
    fila(1, "100.00", "2026-11-07T12:15:00", modalidad="DELIVERY", sede_id=1, nombre="Puca", cantidad=2),
    fila(2, "60.00", "2026-11-07T19:40:00", modalidad="EN_MESA", sede_id=2, metodo="YAPE", nombre="Chicha", cantidad=6),
    fila(3, "40.00", "2026-11-09T19:05:00", modalidad="RECOJO", sede_id=2, nombre="Puca", cantidad=1),
    fila(4, "55.00", "2026-11-08T08:00:00", estado_pago="REEMBOLSADO", reembolsado="2026-11-08T09:00:00"),
    fila(5, "70.00", "2026-11-08T21:00:00", estado_pedido="CANCELADO"),
]


@pytest.mark.parametrize("clave", ["por_dia", "por_hora", "por_modalidad", "por_metodo", "por_sede"])
def test_cada_desglose_suma_las_ventas_netas(clave):
    datos = consultar(FILAS_MIXTAS)
    assert datos["resumen"]["ventas_netas"] == "200.00"
    assert sum(Decimal(f["monto"]) for f in datos[clave]) == Decimal("200.00")


def test_por_hora_tiene_24_horas_con_ceros_y_cuenta_ventas_en_su_hora():
    horas = {f["hora"]: f for f in consultar(FILAS_MIXTAS)["por_hora"]}
    assert sorted(horas) == list(range(24))
    assert horas[12]["monto"] == "100.00" and horas[12]["cantidad"] == 1
    assert horas[19]["monto"] == "100.00" and horas[19]["cantidad"] == 2 and horas[19]["porcentaje"] == 50.0
    assert horas[3]["monto"] == "0.00" and horas[3]["cantidad"] == 0


def test_por_modalidad_incluye_las_tres_y_su_porcentaje():
    datos = {f["modalidad"]: f for f in consultar(FILAS_MIXTAS)["por_modalidad"]}
    assert list(datos) == ["DELIVERY", "RECOJO", "EN_MESA"]
    assert (datos["DELIVERY"]["monto"], datos["DELIVERY"]["porcentaje"]) == ("100.00", 50.0)
    assert (datos["RECOJO"]["monto"], datos["RECOJO"]["porcentaje"]) == ("40.00", 20.0)
    assert (datos["EN_MESA"]["monto"], datos["EN_MESA"]["cantidad"]) == ("60.00", 1)
    sin_ventas = {f["modalidad"]: f for f in consultar([])["por_modalidad"]}
    assert all(f["monto"] == "0.00" and f["porcentaje"] == 0.0 for f in sin_ventas.values())


def test_por_sede_trae_ticket_promedio_y_porcentaje_del_total():
    sedes = {f["sede_id"]: f for f in consultar(FILAS_MIXTAS)["por_sede"]}
    assert (sedes[1]["monto"], sedes[1]["ticket_promedio"], sedes[1]["porcentaje"]) == ("100.00", "100.00", 50.0)
    assert (sedes[2]["monto"], sedes[2]["cantidad"], sedes[2]["ticket_promedio"]) == ("100.00", 2, "50.00")
    assert "por_sede" not in consultar(FILAS_MIXTAS, incluir_sedes=False)  # el Admin de Sede no lo recibe


def test_metodos_y_productos_traen_porcentaje_y_se_ordenan_por_monto_o_unidades():
    datos = consultar(FILAS_MIXTAS)
    assert {f["metodo"]: f["porcentaje"] for f in datos["por_metodo"]} == {"TARJETA": 70.0, "YAPE": 30.0}
    por_monto = datos["por_producto"]
    assert [p["nombre"] for p in por_monto] == ["Puca", "Chicha"]
    assert [p["porcentaje"] for p in por_monto] == [70.0, 30.0]
    por_unidades = consultar(FILAS_MIXTAS, orden_productos="unidades")["por_producto"]
    assert [p["nombre"] for p in por_unidades] == ["Chicha", "Puca"]  # 6 unidades frente a 3


def test_el_porcentaje_de_productos_se_calcula_sobre_todos_aunque_se_muestre_el_top():
    filas = [fila(i, "10.00", "2026-11-07T10:00:00", nombre=f"P{i:02d}") for i in range(1, 13)]
    datos = consultar(filas)
    assert len(datos["por_producto"]) == 10
    assert datos["por_producto"][0]["porcentaje"] == 8.3  # 10 / 120, no 10 / 100


def test_un_orden_de_productos_invalido_es_un_error_de_validacion():
    with pytest.raises(ErrorRangoVentas) as error:
        consultar([], orden_productos="color")
    assert error.value.codigo == "ORDEN_INVALIDO"


# ---------------------------------------------------------------- exportación
def test_el_excel_incluye_las_secciones_nuevas_con_formato_peruano():
    datos = consultar(FILAS_MIXTAS, limite_productos=None)
    libro = load_workbook(BytesIO(ExportadorReportesArchivos().exportar(datos, "xlsx")))
    assert libro.sheetnames == ["Resumen", "Por día", "Por hora", "Por modalidad", "Por método de pago", "Productos", "Por sede"]
    resumen = libro["Resumen"]
    textos = [c.value for fila in resumen.iter_rows() for c in fila if isinstance(c.value, str)]
    assert "Comparación con el periodo anterior (01/11/2026 al 05/11/2026)" in textos
    assert "Rango: 06/11/2026 al 10/11/2026" in textos
    dias = libro["Por día"]
    primera = next(f for f in dias.iter_rows() if f[1].number_format == "dd/mm/yyyy")[1]
    assert primera.value.isoformat().startswith("2026-11-06")
    horas = [f[1].value for f in libro["Por hora"].iter_rows() if f[1].value in ("12:00 p. m.", "7:00 p. m.", "8:00 a. m.", "9:00 p. m.")]
    assert horas == ["12:00 p. m.", "7:00 p. m."]  # solo horas con ventas
    montos = [c for hoja in libro.worksheets for fila in hoja.iter_rows() for c in fila if c.number_format == '"S/" #,##0.00']
    assert montos and all(c.data_type == "n" for c in montos)


def test_el_pdf_incluye_las_secciones_nuevas_y_tolera_datos_sin_ellas():
    exportador = ExportadorReportesArchivos()
    pdf = exportador.exportar(consultar(FILAS_MIXTAS, limite_productos=None), "pdf")
    for texto in (b"Ventas por modalidad", b"Ventas por hora", b"periodo anterior", b"06/11/2026"):
        assert texto in pdf
    antiguo = consultar(FILAS_MIXTAS)
    for clave in ("por_hora", "por_modalidad", "comparacion"):
        antiguo.pop(clave)
    assert exportador.exportar(antiguo, "pdf").startswith(b"%PDF")
    assert exportador.exportar(antiguo, "xlsx")[:2] == b"PK"


def test_ayudantes_de_formato_peruano():
    assert fecha_peru("2026-01-05") == "05/01/2026" and fecha_peru("raro") == "raro"
    assert [hora_12(h) for h in (0, 7, 12, 13, 23)] == ["12:00 a. m.", "7:00 a. m.", "12:00 p. m.", "1:00 p. m.", "11:00 p. m."]
