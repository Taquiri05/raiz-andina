"""Sede activa al crear un pedido (HU-48 CA2): regla de dominio y orden de validación en el servicio."""
import pytest

from app.modules.pedidos.application.service import PedidosApplicationService
from app.modules.pedidos.domain.errores import ErrorPedidos
from app.modules.pedidos.domain.sede import MENSAJE_SEDE_INACTIVA, SEDE_INACTIVA, exigir_sede_activa
from app.utils.exceptions import ServiceError


class SedesFalso:
    def __init__(self, estado):
        self.estado = estado
        self.consultas = []

    def sede_activa(self, sede_id):
        self.consultas.append(sede_id)
        return self.estado


class OperacionesFalso:
    """Imita el orden real: los productos inválidos fallan con 422 al crear."""

    def __init__(self, productos_validos=True):
        self.productos_validos = productos_validos
        self.creados = 0

    def crear_pedido(self, datos, usuario_id=None):
        if not self.productos_validos:
            raise ServiceError("Uno o más productos no están disponibles para confirmar el pedido.", 422)
        self.creados += 1
        return {"id": 1}


def _servicio(estado, productos_validos=True):
    sedes, operaciones = SedesFalso(estado), OperacionesFalso(productos_validos)
    return PedidosApplicationService(operaciones, sedes), sedes, operaciones


def test_sede_activa_deja_pasar_la_creacion():
    servicio, sedes, operaciones = _servicio(True)
    assert servicio.crear_pedido({"sede_id": 3}, usuario_id=None) == {"id": 1}
    assert sedes.consultas == [3] and operaciones.creados == 1


def test_sede_inactiva_se_rechaza_con_409_y_codigo_sin_crear_nada():
    servicio, _, operaciones = _servicio(False)
    with pytest.raises(ErrorPedidos) as error:
        servicio.crear_pedido({"sede_id": 3}, usuario_id=7)
    assert (error.value.status_code, error.value.codigo, error.value.mensaje) == (409, SEDE_INACTIVA, MENSAJE_SEDE_INACTIVA)
    assert operaciones.creados == 0


def test_sede_inactiva_con_productos_invalidos_da_primero_sede_inactiva():
    servicio, _, _ = _servicio(False, productos_validos=False)
    with pytest.raises(ErrorPedidos) as error:
        servicio.crear_pedido({"sede_id": 3})
    assert error.value.codigo == SEDE_INACTIVA  # no el 422 de productos


def test_sede_inexistente_conserva_su_comportamiento_actual():
    # La regla no decide sobre una sede que no existe: sigue el 422 por productos.
    servicio, _, _ = _servicio(None, productos_validos=False)
    with pytest.raises(ServiceError) as error:
        servicio.crear_pedido({"sede_id": 999})
    assert error.value.status_code == 422


def test_la_regla_de_dominio_solo_rechaza_false():
    exigir_sede_activa(True)
    exigir_sede_activa(None)
    with pytest.raises(ErrorPedidos):
        exigir_sede_activa(False)


def test_sede_inactiva_tiene_el_mismo_contrato_en_pedidos_y_lista_de_espera():
    """B2.4: un solo cuerpo `{"error": mensaje, "codigo": "SEDE_INACTIVA"}` en toda la API (409)."""
    from app.modules.lista_espera.domain import reglas as lista_espera
    from app.modules.pedidos.domain.sede import sede_inactiva

    pedidos, espera = sede_inactiva(), lista_espera.sede_inactiva()
    assert (pedidos.mensaje, pedidos.status_code, pedidos.codigo) == (
        espera.mensaje, espera.status_code, espera.codigo
    ) == (MENSAJE_SEDE_INACTIVA, 409, SEDE_INACTIVA)
