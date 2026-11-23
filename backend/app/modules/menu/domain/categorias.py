"""Reglas puras de las categorías de la carta (configurables por sede)."""

# Valores iniciales de cada sede (las 7 categorías históricas del negocio).
CATEGORIAS_INICIALES = (
    "Platos Criollos",
    "Chifas",
    "Alitas",
    "Tallarines",
    "Caldos",
    "Bebidas",
    "Postres",
)

NOMBRE_MIN = 2
NOMBRE_MAX = 100


def normalizar_nombre(nombre: str | None) -> str:
    """Quita espacios sobrantes; la unicidad por sede se compara sin distinguir mayúsculas."""
    return " ".join((nombre or "").split())


def orden_valido(ids_pedidos: list[int], ids_de_la_sede: list[int]) -> bool:
    """El orden nuevo debe listar exactamente las categorías de la sede, una vez cada una."""
    return len(ids_pedidos) == len(set(ids_pedidos)) and set(ids_pedidos) == set(ids_de_la_sede)
