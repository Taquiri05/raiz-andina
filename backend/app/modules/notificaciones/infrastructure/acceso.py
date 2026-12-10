"""Adaptadores SQLAlchemy y JWT requeridos por el tiempo real."""
from typing import Any

from flask_jwt_extended import decode_token

from app.extensions import db, es_token_blocklist
from app.models.lista_espera import ListaEspera
from app.models.pedido import Pedido
from app.models.reserva import Reserva
from app.models.usuario import Usuario
from app.modules.notificaciones.domain.salas import ContextoRealtime, EntradaParaSala, PedidoParaSala


class AutenticadorRealtimeSqlAlchemy:
    """Valida el JWT o token de seguimiento contra las fuentes de verdad."""

    def autenticar_jwt(self, token: str) -> ContextoRealtime | None:
        try:
            claims = decode_token(token)
            if claims.get("type") != "access" or es_token_blocklist(claims["jti"], claims.get("sub"), claims.get("iat")):
                return None
            usuario = db.session.get(Usuario, int(claims["sub"]))
        except Exception:
            return None

        if not usuario or not usuario.activo:
            return None
        return ContextoRealtime.usuario(usuario.id, usuario.rol, usuario.sede_id)

    def autenticar_invitado(
        self, codigo: str, token_seguimiento: str
    ) -> ContextoRealtime | None:
        pedido = Pedido.query.filter_by(codigo=codigo).first()
        if not pedido or not pedido.validar_token_seguimiento(token_seguimiento):
            return None
        return ContextoRealtime.invitado(pedido.id)


    def autenticar_invitado_reserva(
        self, codigo: str, token_reserva: str
    ) -> ContextoRealtime | None:
        reserva = Reserva.query.filter_by(codigo_confirmacion=codigo).first()
        if not reserva or not reserva.validar_token_seguimiento(token_reserva):
            return None
        return ContextoRealtime.invitado_reserva(reserva.id)


    def autenticar_invitado_lista_espera(
        self, entrada_id: int, token: str
    ) -> ContextoRealtime | None:
        import hashlib
        import hmac

        entrada = db.session.get(ListaEspera, entrada_id)
        if entrada is None or entrada.usuario_id is not None or not entrada.token_hash:
            return None
        if not hmac.compare_digest(hashlib.sha256(token.encode("utf-8")).hexdigest(), entrada.token_hash):
            return None
        return ContextoRealtime.invitado_lista_espera(entrada.id)


class RepositorioListaEsperaRealtimeSqlAlchemy:
    """Lectura mínima de una entrada de lista de espera, solo para decidir su sala."""

    def obtener_entrada_para_sala(self, entrada_id: int) -> EntradaParaSala | None:
        entrada = db.session.get(ListaEspera, entrada_id)
        return None if entrada is None else EntradaParaSala(id=entrada.id, usuario_id=entrada.usuario_id)


class RepositorioPedidosRealtimeSqlAlchemy:
    """Lecturas de Pedidos usadas exclusivamente para salas y proyecciones."""

    def obtener_pedido_para_sala(self, pedido_id: int) -> PedidoParaSala | None:
        pedido = db.session.get(Pedido, pedido_id)
        if pedido is None:
            return None
        return PedidoParaSala(
            id=pedido.id,
            sede_id=pedido.sede_id,
            usuario_id=pedido.usuario_id,
            modalidad=pedido.modalidad,
        )

    def obtener_pedido_para_kds(self, pedido_id: int) -> dict[str, Any] | None:
        """Obtiene la proyección KDS sin exponer precios ni datos de pago."""
        try:
            pedido = db.session.get(Pedido, pedido_id)
            if pedido is None:
                return None
            # La representación sigue siendo propiedad de Pedidos; este
            # adaptador solo la solicita para proyectarla al transporte.
            from app.services.takeaway_service import _pedido_a_dict_kds

            return _pedido_a_dict_kds(pedido)
        finally:
            # Igual que la implementación heredada: esta lectura posterior al
            # commit no deja una transacción implícita para la siguiente ruta.
            db.session.rollback()
