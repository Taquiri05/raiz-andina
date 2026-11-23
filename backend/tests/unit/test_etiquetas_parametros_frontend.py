"""Cada parámetro global del seed tiene nombre legible, descripción, unidad y límites en el catálogo del servidor."""
import seed
from app.modules.sedes.domain.catalogo_parametros import CATALOGO, definicion_de, validar_valor_numerico

POR_SEDE = {"bloqueo_reserva_horas", "cancelacion_min_horas", "max_personas_reserva"}  # se guardan por sede (Configuración)


def test_todas_las_claves_del_seed_estan_en_el_catalogo_y_viceversa():
    claves_seed = {clave for clave, _valor, _descripcion in seed.PARAMETROS_GLOBALES}
    assert claves_seed - set(CATALOGO) == set()
    assert set(CATALOGO) - claves_seed == POR_SEDE, "claves del catálogo que no están en el seed"


def test_el_valor_sembrado_y_el_valor_por_defecto_respetan_los_limites():
    for clave, valor, _referencia in seed.PARAMETROS_GLOBALES:
        definicion = definicion_de(clave)
        assert definicion.nombre and definicion.descripcion and definicion.unidad, clave
        assert validar_valor_numerico(definicion, valor) is not None, (clave, valor)
    for definicion in CATALOGO.values():
        assert validar_valor_numerico(definicion, definicion.defecto) is not None, definicion.clave
