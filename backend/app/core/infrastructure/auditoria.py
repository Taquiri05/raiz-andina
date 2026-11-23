"""Adaptador SQLAlchemy de auditoría, aislado de la transacción de negocio."""
from datetime import datetime, time

from flask import has_request_context
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.extensions import db, ip_real_del_cliente
from app.models.auditoria import Auditoria
from app.models.usuario import Usuario


class RepositorioAuditoriaSqlAlchemy:
    """Abre una sesión propia para que fallar al auditar nunca revierta negocio."""

    def rol_actor(self, usuario_id: int) -> str | None:
        with Session(db.engine) as session:
            return session.scalar(select(Usuario.rol).where(Usuario.id == usuario_id))

    def guardar(self, evento: dict) -> None:
        with Session(db.engine) as session:
            session.add(
                Auditoria(
                    **evento,
                    ip=ip_real_del_cliente() if has_request_context() else None,
                )
            )
            session.commit()

    def listar(self, filtros: dict) -> dict:
        query = Auditoria.query
        for clave in ("usuario_id", "sede_id"):
            if filtros.get(clave) is not None:
                query = query.filter(getattr(Auditoria, clave) == filtros[clave])
        if filtros.get("entidad"):
            query = query.filter(Auditoria.entidad == filtros["entidad"])
        if filtros.get("accion"):
            query = query.filter(Auditoria.accion == filtros["accion"])
        if filtros.get("fecha_desde"):
            query = query.filter(Auditoria.created_at >= datetime.combine(filtros["fecha_desde"], time.min))
        if filtros.get("fecha_hasta"):
            query = query.filter(Auditoria.created_at <= datetime.combine(filtros["fecha_hasta"], time.max))
        resultado = query.order_by(Auditoria.created_at.desc(), Auditoria.id.desc()).paginate(
            page=filtros["page"], per_page=filtros["per_page"], error_out=False
        )
        return {
            "items": [fila.to_dict() for fila in resultado.items],
            "total": resultado.total,
            "page": filtros["page"],
            "per_page": filtros["per_page"],
            "pages": resultado.pages,
        }
