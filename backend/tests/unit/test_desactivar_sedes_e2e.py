"""Selección de sedes del script de limpieza `scripts/desactivar_sedes_e2e.py` (función pura, sin base de datos)."""
import importlib.util
from pathlib import Path

RUTA = Path(__file__).resolve().parents[2] / "scripts" / "desactivar_sedes_e2e.py"
_spec = importlib.util.spec_from_file_location("desactivar_sedes_e2e", RUTA)
script = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(script)


def _s(id_, nombre, activa=True):
    return {"id": id_, "nombre": nombre, "activa": activa}


def _nombres(lista):
    return [s["nombre"] for s in lista]


def test_selecciona_solo_activas_con_el_prefijo_exacto():
    sedes = [
        _s(1, "Sede E2E 1730000000"),
        _s(2, "Sede E2E Desactivar 1730000001"),
        _s(3, "Sede E2E 1730000002", activa=False),
    ]
    assert _nombres(script.seleccionar_sedes_e2e(sedes)) == ["Sede E2E 1730000000", "Sede E2E Desactivar 1730000001"]


def test_nunca_toca_las_sembradas_ni_la_sede_fija():
    sedes = [
        _s(1, "Sede 1"), _s(2, "Sede 2"), _s(3, "Sede 3"),
        _s(4, "E2E Sede Inactiva (no usar)"),
        _s(5, "Sede E2E 99"),
    ]
    seleccionadas, excluidas, _ = script.clasificar_sedes(sedes)
    assert _nombres(seleccionadas) == ["Sede E2E 99"]
    assert set(_nombres(excluidas)) == {"Sede 1", "Sede 2", "Sede 3", "E2E Sede Inactiva (no usar)"}


def test_sede_10_y_sede_e2e_sin_espacio_final_no_se_confunden():
    sedes = [_s(1, "Sede 10"), _s(2, "Sede E2E"), _s(3, "Sede E2E "), _s(4, "Sede E2Ex 1"), _s(5, "Sede E2E 7")]
    seleccionadas, _, no_tocadas = script.clasificar_sedes(sedes)
    assert _nombres(seleccionadas) == ["Sede E2E 7"]
    # Los nombres dudosos que mencionan e2e no se tocan y se listan aparte; "Sede 10" ni se menciona.
    assert set(_nombres(no_tocadas)) == {"Sede E2E", "Sede E2E ", "Sede E2Ex 1"}


def test_un_nombre_en_minusculas_o_con_el_prefijo_en_medio_no_se_toca():
    sedes = [_s(1, "sede e2e 5"), _s(2, "Mi Sede E2E 5"), _s(3, "E2E Sede Otra")]
    seleccionadas, _, no_tocadas = script.clasificar_sedes(sedes)
    assert seleccionadas == []
    assert len(no_tocadas) == 3


def test_es_idempotente_tras_desactivar_no_queda_nada_por_hacer():
    sedes = [_s(1, "Sede E2E 1"), _s(2, "Sede E2E 2"), _s(3, "Sede 1")]
    primera = script.seleccionar_sedes_e2e(sedes)
    assert len(primera) == 2
    ya_aplicado = [dict(s, activa=False) if s in primera else s for s in sedes]
    assert script.seleccionar_sedes_e2e(ya_aplicado) == []


def test_las_inactivas_dudosas_ni_se_listan():
    _, _, no_tocadas = script.clasificar_sedes([_s(1, "sede e2e 5", activa=False)])
    assert no_tocadas == []
