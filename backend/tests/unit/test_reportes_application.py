"""Casos de uso de Reportes: contrato histórico y fuente de ventas D1."""
from datetime import date, datetime, time, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from app.modules.reportes.application.service import ServicioReportes
from app.modules.reportes.domain.dashboard import ResumenDelDia, rango_del_dia
from app.modules.reportes.domain.ventas import FilaConsultaVentas

LIMA = ZoneInfo("America/Lima")


class RelojFijo:
    def __init__(self, instante):
        self.instante = instante

    def now(self):
        return self.instante


def fila(*, pedido_id=1, pago_id=1, monto="123.40", confirmado_at=None, nombre="Puca Picante", cantidad=7):
    return FilaConsultaVentas(
        pedido_id=pedido_id, pedido_estado="ENTREGADO", pedido_estado_cambiado_at=datetime(2026, 11, 6, 12),
        sede_id=2, sede_nombre="Sede prueba", sede_activa=True,
        pago_id=pago_id, pago_estado="CONFIRMADO", pago_metodo="TARJETA", pago_monto=Decimal(monto),
        pago_confirmado_at=confirmado_at or datetime(2026, 11, 6, 10), pago_reembolsado_at=None,
        pago_por_devolver_alertado_at=None, detalle_id=pedido_id, producto_id=9,
        producto_nombre=nombre, producto_cantidad=cantidad, producto_precio_unitario=Decimal(monto) / cantidad,
    )


class RepoFalso:
    def __init__(self, reservas=3, filas=()):
        self.args = {}
        self.reservas = reservas
        self.filas = list(filas)

    def contar_reservas_del_dia(self, fecha, sede_id):
        self.args["reservas"] = (fecha, sede_id)
        return self.reservas

    def filas_ventas(self, rango, sede_id):
        self.args["ventas"] = (rango, sede_id)
        return self.filas


def servicio(repo, instante=datetime(2026, 11, 6, 21, 30, tzinfo=LIMA)):
    return ServicioReportes(repo, RelojFijo(instante))


def test_el_rango_del_dia_cubre_de_medianoche_a_medianoche():
    rango = rango_del_dia(date(2026, 11, 6))
    assert rango.inicio == datetime.combine(date(2026, 11, 6), time.min)
    assert rango.fin == datetime.combine(date(2026, 11, 6), time.max)


def test_el_dashboard_conserva_el_contrato_historico_desde_la_fuente_d1():
    resultado = servicio(RepoFalso(filas=[fila()])).dashboard_del_dia(sede_id=2)
    assert resultado == {
        "reservas_hoy": 3,
        "pedidos_hoy": 1,
        "ingresos_estimados": 123.4,
        "platillos_top": [{"nombre": "Puca Picante", "total_pedido": 7}],
    }
    assert isinstance(resultado["ingresos_estimados"], float)


def test_pasa_la_sede_y_una_unica_consulta_fuente():
    repo = RepoFalso(filas=[fila()])
    servicio(repo).dashboard_del_dia(sede_id=2)
    assert repo.args["ventas"][1] == 2
    assert repo.args["ventas"][0].desde == repo.args["ventas"][0].hasta == date(2026, 11, 6)
    assert repo.args["reservas"] == (date(2026, 11, 6), 2)


def test_super_admin_sin_sede_ve_todo():
    repo = RepoFalso(filas=[fila()])
    servicio(repo).dashboard_del_dia()
    assert repo.args["ventas"][1] is None and repo.args["reservas"][1] is None


def test_las_reservas_del_dia_se_filtran_por_la_sede_pedida():
    # El defecto histórico era ignorar la sede al contar reservas.
    repo = RepoFalso()
    servicio(repo).dashboard_del_dia(sede_id=2)
    assert repo.args["reservas"] == (date(2026, 11, 6), 2)


def test_el_dia_es_el_de_lima_aunque_el_instante_este_en_utc():
    repo = RepoFalso(filas=[fila()])
    servicio(repo, datetime(2026, 11, 7, 2, 0, tzinfo=timezone.utc)).dashboard_del_dia()
    assert repo.args["reservas"][0] == date(2026, 11, 6)
    assert repo.args["ventas"][0].desde == date(2026, 11, 6)


def test_un_dia_sin_datos_devuelve_ceros_y_lista_vacia():
    resultado = servicio(RepoFalso(0, [])).dashboard_del_dia()
    assert resultado == {"reservas_hoy": 0, "pedidos_hoy": 0, "ingresos_estimados": 0.0, "platillos_top": []}


def test_resumen_acepta_ingresos_nulos_como_cero():
    assert ResumenDelDia(0, 0, None, ()).a_dict()["ingresos_estimados"] == 0.0
