from dataclasses import dataclass, field

from app.modules.inventario.application import InventarioApplicationService


@dataclass
class OperacionesFalsas:
    llamadas: list[tuple] = field(default_factory=list)

    def crear_insumo(self, datos, sede_id, actor_id):
        self.llamadas.append(("crear", datos, sede_id, actor_id))
        return {"id": 7, **datos, "sede_id": sede_id}


def test_caso_de_uso_crea_insumo_mediante_el_puerto():
    operaciones = OperacionesFalsas()
    servicio = InventarioApplicationService(operaciones)

    creado = servicio.crear_insumo(
        {"nombre": "Papa", "unidad": "KG", "stock_actual": "5", "stock_minimo": "1"},
        sede_id=3,
        actor_id=9,
    )

    assert creado["id"] == 7
    assert operaciones.llamadas == [
        ("crear", {"nombre": "Papa", "unidad": "KG", "stock_actual": "5", "stock_minimo": "1"}, 3, 9)
    ]
