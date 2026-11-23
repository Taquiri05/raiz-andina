"""Repositorio SQLAlchemy de usuarios y tokens de recuperación."""
from datetime import datetime
from typing import Any

from sqlalchemy.exc import IntegrityError

from app.models.cuenta import Cuenta
from app.models.pedido import Pedido
from app.models.sede import Sede
from app.models.token_recuperacion import TokenRecuperacion
from app.models.usuario import Usuario
from app.modules.autenticacion.domain.reglas import ErrorAutenticacion


class RepositorioUsuariosSqlAlchemy:
    """Traduce el ORM heredado al puerto de Autenticación."""

    def __init__(self, session) -> None:
        self._session = session

    @staticmethod
    def _dto(usuario: Usuario) -> dict[str, Any]:
        return {
            "id": usuario.id,
            "nombre": usuario.nombre,
            "email": usuario.email,
            "telefono": usuario.telefono,
            "rol": usuario.rol,
            "sede_id": usuario.sede_id,
            "activo": usuario.activo,
            "ultimo_login_at": usuario.ultimo_login_at,
            "created_at": usuario.created_at,
        }

    def obtener_por_email(self, email: str) -> dict[str, Any] | None:
        usuario = Usuario.query.filter_by(email=email).first()
        return self._dto(usuario) if usuario else None

    def obtener_por_id(self, usuario_id: int) -> dict[str, Any] | None:
        usuario = self._session.get(Usuario, usuario_id)
        return self._dto(usuario) if usuario else None

    def verificar_password(self, usuario: dict[str, Any], password: str) -> bool:
        modelo = self._session.get(Usuario, usuario["id"])
        return bool(modelo and modelo.check_password(password))

    def actualizar_ultimo_login(self, usuario_id: int, ahora: datetime) -> None:
        usuario = self._session.get(Usuario, usuario_id)
        if usuario is not None:
            usuario.ultimo_login_at = ahora
            self._session.commit()

    def crear(self, datos: dict[str, Any], password: str) -> dict[str, Any]:
        usuario = Usuario(**datos)
        usuario.set_password(password)
        self._session.add(usuario)
        self._commit_usuario(usuario)
        return self._dto(usuario)

    def actualizar(self, usuario_id: int, datos: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]] | None:
        usuario = self._session.get(Usuario, usuario_id)
        if usuario is None:
            return None
        antes = self._dto(usuario)
        for campo in ("nombre", "email", "telefono", "rol", "sede_id"):
            if campo in datos:
                setattr(usuario, campo, datos[campo])
        self._commit_usuario(usuario)
        return antes, self._dto(usuario)

    def cambiar_estado(self, usuario_id: int, activo: bool) -> tuple[dict[str, Any], dict[str, Any]] | None:
        usuario = self._session.get(Usuario, usuario_id)
        if usuario is None:
            return None
        antes = self._dto(usuario)
        usuario.activo = activo
        self._commit_usuario(usuario)
        return antes, self._dto(usuario)

    def cambiar_password(self, usuario_id: int, password: str) -> bool:
        usuario = self._session.get(Usuario, usuario_id)
        if usuario is None:
            return False
        usuario.set_password(password)
        self._session.commit()
        return True

    def listar(self) -> list[dict[str, Any]]:
        return [self._dto(usuario) for usuario in Usuario.query.order_by(Usuario.id).all()]

    def invalidar_tokens_recuperacion(self, usuario_id: int, ahora: datetime) -> None:
        TokenRecuperacion.query.filter_by(usuario_id=usuario_id, usado_at=None).update(
            {"usado_at": ahora}
        )

    def crear_token_recuperacion(self, usuario_id: int, token_hash: str, expira_at: datetime) -> None:
        self._session.add(
            TokenRecuperacion(
                usuario_id=usuario_id,
                token_hash=token_hash,
                expira_at=expira_at,
            )
        )
        self._session.commit()

    def consumir_token_recuperacion(self, token_hash: str, ahora: datetime) -> int | None:
        registro = TokenRecuperacion.query.filter_by(token_hash=token_hash).first()
        if registro is None or registro.usado_at is not None or registro.expira_at < ahora:
            return None
        consumido = TokenRecuperacion.query.filter_by(
            id=registro.id, usado_at=None
        ).update({"usado_at": ahora})
        if consumido == 0:
            self._session.rollback()
            return None
        # No confirma aún: el cambio de contraseña siguiente forma el mismo commit.
        return registro.usuario_id

    # ---- consultas de apoyo a las reglas de gestión de cuentas (solo lectura)
    def sede_activa(self, sede_id: int) -> bool | None:
        """True/False según esté activa la sede; None si no existe."""
        sede = self._session.get(Sede, sede_id)
        return None if sede is None else bool(sede.activa)

    def contar_admins_activos(self, sede_id: int, excluyendo_usuario_id: int) -> int:
        return Usuario.query.filter(
            Usuario.rol == "ADMIN_SEDE", Usuario.activo.is_(True), Usuario.sede_id == sede_id,
            Usuario.id != excluyendo_usuario_id,
        ).count()

    def trabajo_en_curso(self, usuario: dict[str, Any]) -> dict[str, int]:
        """Mozo: cuentas de mesa abiertas que atiende. Cocina: pedidos de su sede por preparar o en preparación."""
        if usuario["rol"] == "MOZO":
            n = Cuenta.query.filter_by(mozo_id=usuario["id"], estado="ABIERTA").count()
            return {"cuentas_abiertas": n} if n else {}
        if usuario["rol"] == "COCINA" and usuario.get("sede_id") is not None:
            n = Pedido.query.filter(
                Pedido.sede_id == usuario["sede_id"], Pedido.estado.in_(("RECIBIDO", "EN_PREPARACION")),
            ).count()
            return {"pedidos_en_cocina": n} if n else {}
        return {}

    def _commit_usuario(self, usuario: Usuario) -> None:
        try:
            self._session.commit()
        except IntegrityError as error:
            self._session.rollback()
            if usuario.rol == "COCINA" and usuario.activo:
                raise ErrorAutenticacion(
                    "Ya existe una cuenta de Cocina activa en esta sede. "
                    "Desactívela antes de asignar otra.",
                    409,
                    campo="sede_id",
                ) from error
            raise ErrorAutenticacion(
                "No se pudo guardar el usuario: dato duplicado.", 409
            ) from error
