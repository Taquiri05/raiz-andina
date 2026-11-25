"""Ubicación de las definiciones OpenAPI (YAML) de la API.

Las rutas solo enlazan su definición con `@swag_from(ruta_openapi("<modulo>/<endpoint>.yml"))`; el contenido vive
en `backend/docs/openapi/` para no ensuciar la capa de presentación. Este archivo no importa flasgger.
"""
from pathlib import Path

DIRECTORIO_OPENAPI = Path(__file__).resolve().parents[3] / "docs" / "openapi"


def ruta_openapi(relativa: str) -> str:
    """Ruta absoluta de una definición, p. ej. `ruta_openapi("auth/login.yml")`."""
    return str(DIRECTORIO_OPENAPI / relativa)
