"""Catálogo base de insumos de un restaurante de comida peruana, sin dependencias de infraestructura.

Cada categoría agrupa insumos típicos con su unidad por defecto (una de ``UNIDADES_INSUMO``). Es una constante del
código: no requiere tabla. El administrador solo elige y completa cantidades.
"""
import unicodedata

CATALOGO_INSUMOS: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = (
    ("Carnes y aves", (
        ("Pollo", "KG"), ("Carne de res", "KG"), ("Cerdo", "KG"), ("Chicharrón", "KG"),
        ("Cordero", "KG"), ("Cuy", "UNIDAD"), ("Chorizo", "KG"), ("Panceta", "KG"),
    )),
    ("Pescados y mariscos", (
        ("Pescado (filete)", "KG"), ("Pota", "KG"), ("Camarones", "KG"), ("Conchas negras", "KG"),
        ("Pulpo", "KG"), ("Calamar", "KG"), ("Trucha", "KG"),
    )),
    ("Verduras y tubérculos", (
        ("Papa", "KG"), ("Camote", "KG"), ("Yuca", "KG"), ("Cebolla", "KG"), ("Tomate", "KG"),
        ("Ajo", "KG"), ("Ají amarillo", "KG"), ("Ají panca", "KG"), ("Rocoto", "KG"), ("Culantro", "KG"),
        ("Lechuga", "UNIDAD"), ("Zanahoria", "KG"), ("Choclo", "UNIDAD"), ("Limón", "KG"),
    )),
    ("Granos y cereales", (
        ("Arroz", "KG"), ("Frejol", "KG"), ("Lenteja", "KG"), ("Maíz", "KG"), ("Quinua", "KG"),
        ("Fideos", "KG"), ("Harina", "KG"), ("Pan", "UNIDAD"),
    )),
    ("Lácteos y huevos", (
        ("Leche", "L"), ("Queso", "KG"), ("Huevos", "UNIDAD"), ("Mantequilla", "KG"), ("Crema de leche", "L"),
    )),
    ("Frutas", (
        ("Plátano", "KG"), ("Naranja", "KG"), ("Piña", "KG"), ("Maracuyá", "KG"), ("Fresa", "KG"), ("Papaya", "KG"),
    )),
    ("Bebidas", (
        ("Gaseosa", "UNIDAD"), ("Agua", "UNIDAD"), ("Cerveza", "UNIDAD"), ("Chicha morada", "L"), ("Jugo de fruta", "L"),
    )),
    ("Aceites, condimentos y otros", (
        ("Aceite", "L"), ("Sal", "KG"), ("Pimienta", "G"), ("Comino", "G"), ("Azúcar", "KG"),
        ("Vinagre", "L"), ("Sillao", "ML"), ("Orégano", "G"),
    )),
)

CATEGORIAS_INSUMO: tuple[str, ...] = tuple(nombre for nombre, _ in CATALOGO_INSUMOS)


def catalogo_como_dict() -> dict:
    """Forma pública del catálogo para la API de lectura."""
    return {
        "categorias": [
            {"nombre": nombre, "items": [{"nombre": item, "unidad": unidad} for item, unidad in items]}
            for nombre, items in CATALOGO_INSUMOS
        ]
    }


def normalizar_nombre(nombre: str) -> str:
    """Clave de comparación: sin tildes, en minúsculas y con espacios simples ("Pollo" == "  pollo ")."""
    sin_tildes = "".join(c for c in unicodedata.normalize("NFD", nombre or "") if unicodedata.category(c) != "Mn")
    return " ".join(sin_tildes.lower().split())
