"""Caso de uso de creación de Menú contra un puerto falso."""
from dataclasses import dataclass, field

from app.modules.menu.application.service import MenuApplicationService


@dataclass
class OperacionesMenuFalsas:
    llamadas: list[tuple] = field(default_factory=list)

    def crear_platillo(self, datos, sede_id, actor_id):
        self.llamadas.append((datos, sede_id, actor_id))
        return {"id": 13, **datos, "sede_id": sede_id}


def test_aplicacion_menu_crea_platillo_mediante_el_puerto():
    operaciones = OperacionesMenuFalsas()
    servicio = MenuApplicationService(operaciones)

    creado = servicio.crear_platillo(
        {"nombre": "Ají de gallina", "precio": "24.00"},
        sede_id=3,
        actor_id=8,
    )

    assert creado["id"] == 13
    assert operaciones.llamadas == [
        ({"nombre": "Ají de gallina", "precio": "24.00"}, 3, 8)
    ]
