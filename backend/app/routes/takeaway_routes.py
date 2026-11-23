"""Fachada compatible de los blueprints del módulo Pedidos."""
from app.modules.pedidos.presentation.routes import bp, bp_pedidos

__all__ = ("bp", "bp_pedidos")
