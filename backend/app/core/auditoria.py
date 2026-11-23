"""Composition root de auditoría transversal."""
from app.core.application.auditoria import ServicioAuditoria
from app.core.infrastructure.auditoria import RepositorioAuditoriaSqlAlchemy


def crear_servicio_auditoria() -> ServicioAuditoria:
    return ServicioAuditoria(RepositorioAuditoriaSqlAlchemy())
