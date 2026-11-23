"""Adaptadores Flask-JWT y blocklist Redis."""
from typing import Any

from flask_jwt_extended import create_access_token, create_refresh_token

from app.extensions import agregar_token_blocklist, revocar_sesiones_usuario


def _claims(usuario: dict[str, Any]) -> dict[str, Any]:
    return {
        "user_id": usuario["id"],
        "email": usuario["email"],
        "rol": usuario["rol"],
        "sede_id": usuario.get("sede_id"),
    }


class EmisorJWTFlask:
    """Emite tokens cortos con las mismas claims históricas."""

    def emitir_par(self, usuario: dict[str, Any]) -> dict[str, str]:
        claims = _claims(usuario)
        identidad = str(usuario["id"])
        return {
            "access_token": create_access_token(identity=identidad, additional_claims=claims),
            "refresh_token": create_refresh_token(identity=identidad, additional_claims=claims),
        }

    def emitir_access(self, usuario: dict[str, Any]) -> str:
        return create_access_token(
            identity=str(usuario["id"]), additional_claims=_claims(usuario)
        )


class RevocadorJWTRedis:
    """Conserva la política fail-open encapsulada en la extensión Redis."""

    def revocar(self, jti: str, segundos_restantes: int) -> None:
        agregar_token_blocklist(jti, segundos_restantes)

    def revocar_sesiones_usuario(self, usuario_id: int) -> None:
        """Invalida todos los tokens ya emitidos de la cuenta (access y refresh)."""
        revocar_sesiones_usuario(usuario_id)
