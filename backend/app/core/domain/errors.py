"""Errores de negocio independientes de HTTP e infraestructura."""


class DomainError(Exception):
    """Error base de una regla de dominio incumplida.

    La capa de presentación decide cómo convertirlo a una respuesta HTTP; el
    dominio no conoce códigos de estado ni objetos de Flask.
    """


class InvariantViolation(DomainError):
    """Una entidad o política recibió datos que rompen una invariante."""
