"""Detecta ciclos de importación que pytest oculta (módulos ya cargados por conftest)."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[2]
APP_ROOT = BACKEND / "app"


def _correr(codigo: str) -> subprocess.CompletedProcess:
    entorno = {**os.environ, "USE_FAKE_REDIS": "1"}
    return subprocess.run(
        [sys.executable, "-I", "-c", codigo],
        cwd=BACKEND,
        env=entorno,
        capture_output=True,
        text=True,
        timeout=120,
    )


def _sys_path(codigo: str) -> str:
    return (
        f"import sys; sys.path.insert(0, {str(BACKEND)!r}); "
        "from tests.aislamiento import aislar_pytest; aislar_pytest(); "
        f"{codigo}"
    )


def test_create_app_arranca_en_proceso_limpio():
    resultado = _correr(_sys_path("from app import create_app; create_app('testing')"))
    assert resultado.returncode == 0, resultado.stderr[-2000:]


def _modulos_schemas():
    for ruta in sorted(APP_ROOT.rglob("schemas.py")):
        yield ".".join(ruta.relative_to(BACKEND).with_suffix("").parts)
    yield "app.core.presentation.campos_peru"


@pytest.mark.parametrize("modulo", list(_modulos_schemas()))
def test_schemas_se_importan_solos_sin_ciclos(modulo):
    resultado = _correr(_sys_path(f"import {modulo}"))
    assert resultado.returncode == 0, resultado.stderr[-2000:]
