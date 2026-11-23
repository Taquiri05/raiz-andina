"""Casos de uso de Sedes con puertos falsos, sin Flask ni base de datos."""
import pytest

from app.modules.sedes.application.service import ServicioSedes
from app.modules.sedes.domain.configuracion import ErrorReglaSedes


class RepositorioFalso:
    def __init__(self):
        self.sedes = {1: {"id": 1, "nombre": "Centro", "activa": True}}
        self.parametros = {1: {"id": 1, "clave": "moneda", "valor": "PEN", "sede_id": None}}
        self.configuraciones_guardadas = []

    def listar_activas(self): return [s for s in self.sedes.values() if s["activa"]]
    def listar_todas(self): return list(self.sedes.values())
    def existe_nombre(self, nombre, excluir_id=None): return any(s["nombre"] == nombre and s["id"] != excluir_id for s in self.sedes.values())
    def crear_sede(self, datos):
        sede = {"id": 2, "activa": True, **datos}; self.sedes[2] = sede; return sede
    def obtener_sede(self, sede_id): return self.sedes.get(sede_id)
    def actualizar_sede(self, sede_id, datos):
        antes = dict(self.sedes[sede_id]); self.sedes[sede_id].update(datos); return antes, dict(self.sedes[sede_id])
    def cambiar_estado_sede(self, sede_id, activa):
        if sede_id not in self.sedes: return None
        antes = dict(self.sedes[sede_id]); self.sedes[sede_id]["activa"] = activa; return antes, dict(self.sedes[sede_id])
    def obtener_configuracion(self, _sede_id): return {"moneda": "PEN"}
    def guardar_configuracion(self, items, sede_id): self.configuraciones_guardadas.append((items, sede_id))
    def listar_parametros(self): return list(self.parametros.values())
    def actualizar_parametro(self, parametro_id, valor):
        parametro = self.parametros.get(parametro_id)
        if parametro is None: return None
        antes = dict(parametro); parametro["valor"] = valor; return antes, dict(parametro)


class AuditoriaFalsa:
    def __init__(self): self.eventos = []
    def __call__(self, *args, **kwargs): self.eventos.append((args, kwargs))


def _servicio():
    repositorio = RepositorioFalso(); auditoria = AuditoriaFalsa()
    return ServicioSedes(repositorio, auditoria), repositorio, auditoria


def test_no_crea_sede_con_nombre_duplicado_y_no_audita():
    servicio, _, auditoria = _servicio()
    with pytest.raises(ErrorReglaSedes) as error:
        servicio.crear_sede({"nombre": "Centro"})
    assert error.value.status_code == 409
    assert auditoria.eventos == []


def test_actualiza_sede_y_registra_auditoria_despues_de_persistir():
    servicio, repositorio, auditoria = _servicio()
    resultado = servicio.actualizar_sede(1, {"nombre": "Centro Norte"}, actor_id=9)
    assert resultado["nombre"] == "Centro Norte"
    assert repositorio.sedes[1]["nombre"] == "Centro Norte"
    assert auditoria.eventos[0][0][2:5] == ("EDITAR", "sedes", 1)


def test_configuracion_acepta_formato_historico_y_respeta_el_alcance_de_sede():
    servicio, repositorio, _ = _servicio()
    servicio.actualizar_configuracion({"moneda": "USD"}, sede_id=3)
    assert repositorio.configuraciones_guardadas == [([{"clave": "moneda", "valor": "USD"}], 3)]


def test_parametro_rechaza_booleano_y_no_persistencia_el_valor_invalido():
    servicio, repositorio, _ = _servicio()
    with pytest.raises(ErrorReglaSedes) as error:
        servicio.actualizar_parametro(1, True)
    assert error.value.campo == "valor"
    assert repositorio.parametros[1]["valor"] == "PEN"
