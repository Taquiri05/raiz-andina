"""Escrituras atómicas ante peticiones simultáneas sobre claves únicas (favoritos, calificaciones, recomendado).

UPDATE-y-luego-INSERT interbloquea en MySQL (dos transacciones toman el bloqueo de hueco y ambas insertan), así que se
usa un upsert de UNA sola sentencia (`INSERT ... ON DUPLICATE KEY UPDATE`; `ON CONFLICT` en SQLite, que usan las
pruebas). Como InnoDB puede elegir una transacción como víctima de un interbloqueo aun así, la operación se repite.
"""
import random
import time
from collections.abc import Callable
from typing import Any

from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import OperationalError

CODIGOS_REINTENTABLES = {1213, 1205}  # interbloqueo, tiempo de espera de bloqueo
INTENTOS = 5


def upsert(session: Any, modelo: Any, valores: dict, *, claves: list[str], actualizar: dict | None) -> None:
    """Inserta o, si la clave única ya existe, actualiza `actualizar` (None = no hacer nada)."""
    dialecto = session.get_bind().dialect.name
    if dialecto == "mysql":
        sentencia = mysql_insert(modelo).values(**valores)
        sentencia = sentencia.on_duplicate_key_update(**(actualizar or {claves[0]: valores[claves[0]]}))
    else:
        sentencia = sqlite_insert(modelo).values(**valores)
        sentencia = (
            sentencia.on_conflict_do_update(index_elements=claves, set_=actualizar)
            if actualizar
            else sentencia.on_conflict_do_nothing(index_elements=claves)
        )
    session.execute(sentencia)


def con_reintento(session: Any, operacion: Callable[[], Any]) -> Any:
    """Ejecuta `operacion()` y confirma; ante un interbloqueo revierte y repite (con una pausa corta al azar)."""
    for intento in range(1, INTENTOS + 1):
        try:
            resultado = operacion()
            session.commit()
            return resultado
        except OperationalError as error:
            session.rollback()
            codigo = error.orig.args[0] if getattr(error, "orig", None) is not None and error.orig.args else None
            if codigo not in CODIGOS_REINTENTABLES or intento == INTENTOS:
                raise
            time.sleep(random.uniform(0.005, 0.03) * intento)
    raise RuntimeError("inalcanzable")
