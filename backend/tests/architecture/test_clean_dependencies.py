"""Reglas ejecutables de Clean Architecture para el monolito modular.

No importa módulos de la aplicación: analiza el AST para que una violación de
dependencias falle antes de iniciar Flask, base de datos o Redis.
"""
import ast
from pathlib import Path

from .legacy_exceptions import (
    LEGACY_DIRECT_DEPENDENCY_EXCEPTIONS,
    MAX_LEGACY_DIRECT_DEPENDENCY_EXCEPTIONS,
)


BACKEND_ROOT = Path(__file__).resolve().parents[2]
APP_ROOT = BACKEND_ROOT / "app"
FRAMEWORK_IMPORTS = {
    "flask",
    "flask_sqlalchemy",
    "sqlalchemy",
    "marshmallow",
    "redis",
    "rq",
    "rq_scheduler",
    "flask_socketio",
    "cloudinary",
    "requests",
}
OUTER_APP_PREFIXES = (
    "app.extensions",
    "app.models",
    "app.routes",
    "app.services",
    "app.integrations",
)


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    encontrados: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            encontrados.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            encontrados.add(node.module)
    return encontrados


def _module_name(path: Path) -> str:
    relative = path.relative_to(BACKEND_ROOT).with_suffix("")
    return ".".join(relative.parts)


def _python_files(path: Path):
    return (file for file in path.rglob("*.py") if file.name != "__init__.py")


def _is_framework(import_name: str) -> bool:
    return import_name.split(".")[0] in FRAMEWORK_IMPORTS


def _is_outer_app(import_name: str) -> bool:
    return import_name.startswith(OUTER_APP_PREFIXES)


def _module_layer(path: Path) -> tuple[str | None, str | None]:
    parts = path.relative_to(APP_ROOT).parts
    if len(parts) >= 2 and parts[0] == "core":
        return None, parts[1]
    if len(parts) >= 3 and parts[0] == "modules":
        return parts[1], parts[2]
    return None, None


def _clean_layer_files():
    for directory in (APP_ROOT / "core", APP_ROOT / "modules"):
        for path in _python_files(directory):
            module, layer = _module_layer(path)
            if layer in {"domain", "application", "infrastructure", "presentation"}:
                yield path, module, layer


def _violations_for_clean_file(path: Path, module: str | None, layer: str) -> set[str]:
    violations: set[str] = set()
    for imported in _imports(path):
        if layer == "domain":
            if _is_framework(imported) or _is_outer_app(imported):
                violations.add(imported)
            if imported.startswith(("app.core.application", "app.core.infrastructure", "app.core.presentation")):
                violations.add(imported)
            if imported.startswith("app.modules"):
                parts = imported.split(".")
                if len(parts) < 4 or parts[2] != module or parts[3] != "domain":
                    violations.add(imported)
        elif layer == "application":
            if _is_framework(imported) or _is_outer_app(imported):
                violations.add(imported)
            if imported.startswith(("app.core.infrastructure", "app.core.presentation")):
                violations.add(imported)
            if imported.startswith("app.modules") and any(
                segment in {"infrastructure", "presentation"}
                for segment in imported.split(".")
            ):
                violations.add(imported)
        elif layer == "infrastructure":
            if imported.startswith("app.core.presentation") or (
                imported.startswith("app.modules")
                and "presentation" in imported.split(".")
            ):
                violations.add(imported)
        elif layer == "presentation":
            if _is_outer_app(imported) or imported.startswith("app.core.infrastructure"):
                violations.add(imported)
            if imported.startswith("app.modules") and "infrastructure" in imported.split("."):
                violations.add(imported)
    return violations


def test_capas_nuevas_respetan_la_regla_de_dependencia():
    violaciones: list[str] = []
    for path, module, layer in _clean_layer_files():
        for imported in sorted(_violations_for_clean_file(path, module, layer)):
            violaciones.append(f"{_module_name(path)} ({layer}) importa {imported}")

    assert not violaciones, "\n".join(violaciones)


def _legacy_direct_dependency_sources() -> set[str]:
    paths = [
        *(APP_ROOT / "services").glob("*.py"),
        *(APP_ROOT / "jobs").glob("*.py"),
        APP_ROOT / "sockets.py",
        *(APP_ROOT / "routes").glob("*.py"),
    ]
    sources: set[str] = set()
    for path in paths:
        if not path.exists() or path.name == "__init__.py":
            continue
        imports = _imports(path)
        module_name = _module_name(path)
        if module_name.startswith("app.routes"):
            forbidden = any(
                imported.startswith(("app.models", "app.integrations"))
                for imported in imports
            )
        elif module_name == "app.sockets":
            forbidden = any(imported.startswith("app.models") for imported in imports)
        else:
            forbidden = any(
                imported.startswith(("app.extensions", "app.models", "app.integrations"))
                or imported.split(".")[0] == "cloudinary"
                for imported in imports
            )
        if forbidden:
            sources.add(module_name)
    return sources


def test_dependencias_heredadas_estan_documentadas_y_solo_disminuyen():
    detectadas = _legacy_direct_dependency_sources()

    assert detectadas == set(LEGACY_DIRECT_DEPENDENCY_EXCEPTIONS), (
        "Las dependencias heredadas deben documentarse de forma explícita. "
        f"Detectadas={sorted(detectadas)}; "
        f"Documentadas={sorted(LEGACY_DIRECT_DEPENDENCY_EXCEPTIONS)}"
    )
    assert len(LEGACY_DIRECT_DEPENDENCY_EXCEPTIONS) <= (
        MAX_LEGACY_DIRECT_DEPENDENCY_EXCEPTIONS
    ), "La lista de excepciones heredadas no puede crecer."


def test_rutas_heredadas_no_importan_modelos_ni_adaptadores_sin_excepcion():
    for path in _python_files(APP_ROOT / "routes"):
        imports = _imports(path)
        forbidden = {
            imported
            for imported in imports
            if imported.startswith(("app.models", "app.integrations"))
        }
        if forbidden:
            assert _module_name(path) in LEGACY_DIRECT_DEPENDENCY_EXCEPTIONS, (
                f"{_module_name(path)} importa directamente {sorted(forbidden)}"
            )
