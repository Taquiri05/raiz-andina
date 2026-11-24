"""Dependencias heredadas permitidas temporalmente.

Cada entrada representaría un archivo que aún cruza capas globales. Con la
migración de Reportes no queda ninguna: la lista debe permanecer vacía y la
prueba de arquitectura impide agregar excepciones nuevas.
"""

LEGACY_DIRECT_DEPENDENCY_EXCEPTIONS: dict[str, str] = {}

# La prueba impide que se agreguen excepciones nuevas.
MAX_LEGACY_DIRECT_DEPENDENCY_EXCEPTIONS = 0
