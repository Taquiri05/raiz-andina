"""Paginación pura de listados administrativos."""
from app.core.domain.paginacion import Paginacion, pagina_de, paginacion_solicitada


def test_sin_parametros_no_pagina():
    assert paginacion_solicitada(None, None) is None


def test_defecto_es_pagina_uno_de_veinte():
    assert paginacion_solicitada(None, 5) == Paginacion(1, 5)
    assert paginacion_solicitada(3, None) == Paginacion(3, 20)


def test_acota_pagina_y_tamano():
    assert paginacion_solicitada(0, 0) == Paginacion(1, 1)
    assert paginacion_solicitada(-4, 500) == Paginacion(1, 100)


def test_desplazamiento_y_forma_de_la_pagina():
    paginacion = Paginacion(page=3, page_size=20)
    assert paginacion.desplazamiento == 40
    assert pagina_de(["a"], 41, paginacion) == {
        "items": ["a"], "total": 41, "page": 3, "page_size": 20, "pages": 3,
    }
    assert pagina_de([], 0, paginacion)["pages"] == 1
