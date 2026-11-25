"""Exporta la especificación OpenAPI (/apispec.json) a docs/openapi/openapi.json para versionarla como evidencia.

Uso (desde backend/):  python scripts/exportar_openapi.py [ruta_de_salida]

Usa la configuración «testing» (SQLite en memoria): no se conecta a ninguna base real ni lee backend/.env.
"""
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app import create_app  # noqa: E402

DESTINO_POR_DEFECTO = BACKEND.parent / "docs" / "openapi" / "openapi.json"


def exportar(destino: Path) -> int:
    aplicacion = create_app("testing")
    respuesta = aplicacion.test_client().get("/apispec.json")
    if respuesta.status_code != 200:
        raise SystemExit(f"/apispec.json respondió {respuesta.status_code}; ¿SWAGGER_ENABLED está activo?")
    especificacion = respuesta.get_json()
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(especificacion, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return len(especificacion["paths"])


if __name__ == "__main__":
    salida = Path(sys.argv[1]) if len(sys.argv) > 1 else DESTINO_POR_DEFECTO
    print(f"{exportar(salida)} rutas exportadas a {salida}")
