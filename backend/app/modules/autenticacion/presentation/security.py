"""Adaptadores Flask para RBAC y alcance de sede."""
from functools import wraps
from typing import Optional

from flask import jsonify
from flask_jwt_extended import get_jwt, jwt_required


def rol_requerido(*roles):
    """Exige un JWT válido con uno de los roles permitidos; niega con 403."""
    def decorator(funcion):
        @wraps(funcion)
        @jwt_required()
        def wrapper(*args, **kwargs):
            if get_jwt().get("rol") not in roles:
                return jsonify({"error": "Acceso denegado"}), 403
            return funcion(*args, **kwargs)
        return wrapper
    return decorator


def staff_requerido(funcion):
    return rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")(funcion)


def alcance_sede_actual() -> Optional[int]:
    claims = get_jwt()
    return None if claims.get("rol") == "SUPER_ADMIN" else claims.get("sede_id")
