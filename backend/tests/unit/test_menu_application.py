"""Contratos puros de aplicación del módulo Menú."""
from app.modules.menu.application.service import MenuApplicationService
from app.modules.menu.domain import disponibilidad_producto


class OperacionesFalsas:
    def __init__(self):
        self.llamadas = []

    def listar_categorias_publicas(self, sede_id, consulta_publica=None):
        return [{"sede_id": sede_id}]

    def establecer_agotado_automatico(self, producto_id, agotado):
        self.llamadas.append((producto_id, agotado))
        return {"id": producto_id, "agotado_auto": agotado}


def test_aplicacion_menu_depende_del_puerto_y_no_de_la_infraestructura():
    operaciones = OperacionesFalsas()
    servicio = MenuApplicationService(operaciones)

    assert servicio.listar_categorias_publicas(4) == [{"sede_id": 4}]
    assert servicio.marcar_agotado_automatico(8, True) == {"id": 8, "agotado_auto": True}
    assert operaciones.llamadas == [(8, True)]


def test_regla_pura_de_disponibilidad_producto():
    assert disponibilidad_producto(activo=True, agotado_manual=False, agotado_auto=False)
    assert not disponibilidad_producto(activo=True, agotado_manual=False, agotado_auto=True)
