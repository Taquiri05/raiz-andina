"""Acceso a una reserva: dueño registrado o invitado con token (Clean 6.74, D1-A).

Reglas puras, sin Flask ni base de datos. El token del invitado sigue el patrón de
seguimiento de pedidos: 32 bytes aleatorios, solo se guarda el SHA-256 y la comparación
es en tiempo constante.
"""
import hashlib
import hmac
import secrets
from dataclasses import dataclass

from .reglas import ErrorReglaReserva

# Mismo mensaje que ya devolvía POST /api/reservas/cancelar para un código inexistente:
# todo rechazo de acceso es un 404 idéntico, así no se revela si la reserva existe.
MENSAJE_RESERVA_NO_ENCONTRADA = "Código de confirmación no encontrado."

CAMPOS_VISTA_PUBLICA = (
    "id", "codigo_confirmacion", "estado", "fecha", "hora", "num_personas",
    "tipo_ocasion", "sede_id", "mesa_numero", "cliente_nombre", "cliente_contacto",
)


@dataclass(frozen=True, slots=True)
class CredencialReserva:
    """Lo que presenta quien consulta o cancela: el JWT de un cliente y/o el token de un invitado."""

    usuario_id: int | None = None
    token: str | None = None


def error_reserva_no_encontrada() -> ErrorReglaReserva:
    return ErrorReglaReserva(MENSAJE_RESERVA_NO_ENCONTRADA, 404)


def generar_token_reserva() -> str:
    return secrets.token_urlsafe(32)


def hash_token_reserva(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def token_reserva_valido(hash_guardado: str | None, token: str | None) -> bool:
    if not token or not hash_guardado:
        return False
    return hmac.compare_digest(hash_guardado, hash_token_reserva(token))


def tiene_dueno(reserva: dict) -> bool:
    """Una reserva nueva tiene dueño registrado o hash de token; las anteriores a Clean 6.73, ninguno."""
    return reserva.get("usuario_id") is not None or bool(reserva.get("seguimiento_token_hash"))


def autoriza_acceso(reserva: dict, credencial: CredencialReserva | None) -> bool:
    """Dueño registrado (mismo usuario) o invitado con el token de esa reserva."""
    if credencial is None:
        return False
    dueno = reserva.get("usuario_id")
    if dueno is not None and credencial.usuario_id == dueno:
        return True
    return token_reserva_valido(reserva.get("seguimiento_token_hash"), credencial.token)


def vista_publica(reserva: dict) -> dict:
    """Solo los campos aptos para el cliente; nunca el hash, el usuario ni datos internos."""
    vista = {campo: reserva.get(campo) for campo in CAMPOS_VISTA_PUBLICA if campo in reserva}
    if hasattr(vista.get("fecha"), "isoformat"):
        vista["fecha"] = vista["fecha"].isoformat()
    if hasattr(vista.get("hora"), "isoformat"):
        vista["hora"] = str(vista["hora"])
    return vista
