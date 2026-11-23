"""Resguardos y determinismo declarativo de la siembra de ventas E2E."""
import importlib.util
from pathlib import Path

import pytest


def _modulo():
    ruta = Path(__file__).parents[2] / "scripts" / "sembrar_datos_ventas.py"
    especificacion = importlib.util.spec_from_file_location("sembrar_datos_ventas", ruta)
    modulo = importlib.util.module_from_spec(especificacion)
    assert especificacion.loader is not None
    especificacion.loader.exec_module(modulo)
    return modulo


class Conexion:
    def __init__(self, nombre):
        self.nombre = nombre

    def execute(self, _consulta):
        return self

    def scalar_one(self):
        return self.nombre


@pytest.mark.parametrize("nombre", ["raiz_andina_dev", "raiz_andina_verif", "otra"])
def test_rechaza_bases_distintas_de_e2e(nombre):
    modulo = _modulo()
    with pytest.raises(modulo.SiembraNoPermitida):
        modulo.verificar_resguardos(entorno="development", host="localhost", conexion=Conexion(nombre), pedidos_existentes=0)


def test_rechaza_produccion_host_remoto_y_base_con_pedidos():
    modulo = _modulo()
    with pytest.raises(modulo.SiembraNoPermitida):
        modulo.verificar_resguardos(entorno="production", host="localhost", conexion=Conexion(modulo.BASE_E2E), pedidos_existentes=0)
    with pytest.raises(modulo.SiembraNoPermitida):
        modulo.verificar_resguardos(entorno="development", host="remoto.example", conexion=Conexion(modulo.BASE_E2E), pedidos_existentes=0)
    with pytest.raises(modulo.SiembraNoPermitida):
        modulo.verificar_resguardos(entorno="development", host="localhost", conexion=Conexion(modulo.BASE_E2E), pedidos_existentes=1)


def test_codigos_y_semilla_son_deterministas():
    modulo = _modulo()
    assert modulo._codigo(1000) == "RA-D001000"
    assert modulo._codigo_cupon(12) == "CUP0000012"
    assert [modulo.random.Random(modulo.SEMILLA).randrange(1000) for _ in range(3)] == [439, 439, 439]
