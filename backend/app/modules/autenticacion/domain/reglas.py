"""Reglas de negocio puras para usuarios y alcance de sede."""
from hashlib import sha256
from typing import Any


ROLES_QUE_REQUIEREN_SEDE = frozenset(("ADMIN_SEDE", "COCINA", "MOZO"))


class ErrorAutenticacion(Exception):
    """Error de caso de uso traducible por la capa de presentación."""

    def __init__(
        self, mensaje: str, status_code: int, campo: str | None = None, codigo: str | None = None,
        detalle: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.status_code = status_code
        self.campo = campo
        self.codigo = codigo      # formato nuevo: {"error", "codigo"} (+ "detalle" si lo hay)
        self.detalle = detalle


def validar_rol_requiere_sede(rol: str, sede_id: int | None) -> None:
    """ADMIN_SEDE, COCINA y MOZO no pueden existir sin sede asignada."""
    if rol in ROLES_QUE_REQUIEREN_SEDE and sede_id is None:
        raise ErrorAutenticacion(
            "Las cuentas de Administrador de Sede, de Cocina y de Mozo requieren una sede asignada.",
            400,
            campo="sede_id",
        )


def verificar_alcance_sede(alcance_sede: int | None, sede_id_recurso: int | None) -> None:
    """Evita revelar recursos de una sede distinta al actor autenticado."""
    if alcance_sede is not None and sede_id_recurso != alcance_sede:
        raise ErrorAutenticacion("Recurso no encontrado.", 404)


def hash_token_recuperacion(token: str) -> str:
    """Devuelve el único valor que puede persistirse de un token de recuperación."""
    return sha256(token.encode("utf-8")).hexdigest()


ROLES_PERSONAL = frozenset(("ADMIN_SEDE", "COCINA", "MOZO"))


def usuario_listado(usuario: dict[str, Any]) -> dict[str, Any]:
    """Fila del listado de cuentas: contrato público más creación y último acceso (hora de Lima, sin zona)."""
    resultado = usuario_publico(usuario, True)
    ultimo = usuario.get("ultimo_login_at")
    resultado["ultimo_acceso"] = ultimo.isoformat() if hasattr(ultimo, "isoformat") else ultimo
    return resultado


def usuario_publico(usuario: dict[str, Any], incluir_created_at: bool = True) -> dict[str, Any]:
    """Elimina credenciales y conserva el contrato público histórico."""
    resultado = {
        clave: usuario.get(clave)
        for clave in ("id", "nombre", "email", "telefono", "rol", "sede_id", "activo")
    }
    if incluir_created_at and usuario.get("created_at") is not None:
        created_at = usuario["created_at"]
        resultado["created_at"] = (
            created_at.isoformat() if hasattr(created_at, "isoformat") else created_at
        )
    return resultado
