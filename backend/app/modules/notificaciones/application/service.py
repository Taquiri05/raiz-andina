"""Casos de uso para autorizar salas y proyectar eventos de dominio."""
from typing import Any

from app.modules.notificaciones.domain.salas import (
    ContextoRealtime,
    EntradaParaSala,
    PedidoParaSala,
    puede_recibir_alertas_inventario,
    puede_seguir_lista_espera,
    puede_seguir_reserva,
    puede_seguir_pedido,
    puede_unirse_a_su_cuenta,
    puede_unirse_reportes_personales,
    puede_unirse_salon,
    puede_unirse_kds,
    sala_admin_sede,
    sala_kds,
    sala_lista_espera,
    sala_mozo,
    sala_pedido,
    sala_reserva,
    sala_usuario,
)

from .ports import (
    AutenticadorRealtime,
    RealtimePublisher,
    RepositorioListaEsperaRealtime,
    RepositorioPedidosRealtime,
)


class ServicioNotificaciones:
    """Orquesta el acceso en tiempo real sin conocer Flask, ORM ni Socket.IO."""

    def __init__(
        self,
        autenticador: AutenticadorRealtime,
        pedidos: RepositorioPedidosRealtime,
        realtime: RealtimePublisher,
        listas: RepositorioListaEsperaRealtime | None = None,
    ) -> None:
        self._autenticador = autenticador
        self._pedidos = pedidos
        self._realtime = realtime
        self._listas = listas

    def autenticar_handshake(self, auth: object) -> ContextoRealtime | None:
        if not isinstance(auth, dict):
            return None
        token = auth.get("token")
        if isinstance(token, str):
            contexto = self._autenticador.autenticar_jwt(token)
            if contexto is not None:
                return contexto

        codigo = auth.get("pedido_codigo")
        token_seguimiento = auth.get("seguimiento_token")
        if isinstance(codigo, str) and isinstance(token_seguimiento, str):
            return self._autenticador.autenticar_invitado(codigo, token_seguimiento)

        codigo_reserva = auth.get("reserva_codigo")
        token_reserva = auth.get("reserva_token")
        if isinstance(codigo_reserva, str) and isinstance(token_reserva, str):
            return self._autenticador.autenticar_invitado_reserva(codigo_reserva, token_reserva)

        id_lista = auth.get("lista_espera_id")
        token_lista = auth.get("lista_espera_token")
        if isinstance(token_lista, str) and isinstance(id_lista, int) and not isinstance(id_lista, bool):
            return self._autenticador.autenticar_invitado_lista_espera(id_lista, token_lista)
        return None

    def reserva_autorizada(self, contexto: ContextoRealtime | None, reserva_id: int) -> bool:
        return puede_seguir_reserva(contexto, reserva_id)

    def lista_espera_autorizada(
        self, contexto: ContextoRealtime | None, entrada_id: int
    ) -> EntradaParaSala | None:
        """El servidor decide: el JWT del dueño o el token de ESA entrada; nadie más se une."""
        entrada = self._listas.obtener_entrada_para_sala(entrada_id) if self._listas else None
        if entrada is None or not puede_seguir_lista_espera(contexto, entrada):
            return None
        return entrada

    def notificar_lista_espera(self, datos: dict[str, Any]) -> None:
        """HU-38 / RF-NOT-04: solo viajan {id, estado, sede_id, fecha, hora}, a la sala de la entrada."""
        payload = {
            "id": datos["id"],
            "estado": datos["estado"],
            "sede_id": datos["sede_id"],
            "fecha": datos["fecha"],
            "hora": datos["hora"],
        }
        self._realtime.emitir("lista_espera_actualizada", payload, sala_lista_espera(datos["id"]))

    def notificar_reserva(self, evento: str, datos: dict[str, Any]) -> None:
        """RF-NOT-04: avisa a la reserva (su dueño) y al administrador de la sede.

        `evento` es creada, cancelada o asistio. El registrado la recibe en su sala de usuario;
        el invitado, en la sala de su reserva. No viaja ningún dato personal ni el código.
        """
        payload = {
            "evento": evento,
            "reserva_id": datos["reserva_id"],
            "sede_id": datos["sede_id"],
            "estado": datos["estado"],
            "fecha": datos.get("fecha"),
            "hora": datos.get("hora"),
            "mesa_numero": datos.get("mesa_numero"),
        }
        if datos.get("motivo"):
            payload["motivo"] = datos["motivo"]
        if datos.get("usuario_id") is not None:
            self._realtime.emitir("reserva_actualizada", payload, sala_usuario(datos["usuario_id"]))
        else:
            self._realtime.emitir("reserva_actualizada", payload, sala_reserva(datos["reserva_id"]))
        self._realtime.emitir("reserva_actualizada", payload, sala_admin_sede(datos["sede_id"]))

    def pedido_autorizado(
        self, contexto: ContextoRealtime | None, pedido_id: int
    ) -> PedidoParaSala | None:
        pedido = self._pedidos.obtener_pedido_para_sala(pedido_id)
        if pedido is None or not puede_seguir_pedido(contexto, pedido):
            return None
        return pedido

    def kds_autorizado(self, contexto: ContextoRealtime | None, sede_id: int) -> bool:
        return puede_unirse_kds(contexto, sede_id)

    def alertas_inventario_autorizadas(
        self, contexto: ContextoRealtime | None, sede_id: int
    ) -> bool:
        return puede_recibir_alertas_inventario(contexto, sede_id)

    def cuenta_propia_autorizada(self, contexto: ContextoRealtime | None) -> bool:
        return puede_unirse_a_su_cuenta(contexto)

    def reportes_personales_autorizados(self, contexto: ContextoRealtime | None) -> bool:
        return puede_unirse_reportes_personales(contexto)

    def notificar_nivel_cambiado(self, datos: dict[str, Any]) -> None:
        """HU-41 CA3: el cliente ve su cambio de nivel al instante."""
        payload = {k: datos[k] for k in ("nivel", "nivel_anterior", "sube")}
        self._realtime.emitir("nivel_cambiado", payload, sala_usuario(datos["usuario_id"]))

    def notificar_puntos_acreditados(self, datos: dict[str, Any]) -> None:
        payload = {k: datos[k] for k in ("puntos", "saldo", "pedido_id")}
        self._realtime.emitir("puntos_actualizados", payload, sala_usuario(datos["usuario_id"]))

    def salon_autorizado(self, contexto: ContextoRealtime | None, sede_id: int) -> bool:
        return puede_unirse_salon(contexto, sede_id)

    def notificar_pedido_actualizado(self, datos: dict[str, Any]) -> None:
        """Proyecta un cambio de pedido ya confirmado a sus dos salas."""
        payload = {
            "pedido_id": datos["pedido_id"],
            "codigo": datos["codigo"],
            "estado": datos["estado"],
            "estado_pago": datos["estado_pago"],
        }
        self._realtime.emitir("pedido_actualizado", payload, sala_pedido(datos["pedido_id"]))
        self._realtime.emitir("pedido_actualizado", payload, sala_kds(datos["sede_id"]))

    def notificar_pago_confirmado(self, datos: dict[str, Any]) -> None:
        """Mantiene las proyecciones de estado y la entrada nueva del KDS."""
        self.notificar_pedido_actualizado(datos)
        pedido = self._pedidos.obtener_pedido_para_kds(datos["pedido_id"])
        if pedido is not None:
            self._realtime.emitir("nuevo_pedido", pedido, sala_kds(pedido["sede_id"]))

    def notificar_mesa_estado(self, datos: dict[str, Any]) -> None:
        """RF-MES-01: el estado de una mesa cambió; lo ve el salón de esa sede."""
        payload = {k: datos[k] for k in ("mesa_id", "numero", "estado", "sede_id")}
        self._realtime.emitir("mesa_estado", payload, sala_mozo(datos["sede_id"]))

    def notificar_cuenta_actualizada(self, datos: dict[str, Any]) -> None:
        payload = {"cuenta_id": datos["cuenta_id"], "sede_id": datos["sede_id"]}
        self._realtime.emitir("cuenta_actualizada", payload, sala_mozo(datos["sede_id"]))

    def notificar_pedido_de_mesa(self, datos: dict[str, Any]) -> None:
        """RF-NOT-07: cocina marcó Listo un pedido en mesa; se avisa al salón."""
        if datos.get("modalidad") != "EN_MESA":
            return
        sala = sala_mozo(datos["sede_id"])
        if datos["estado"] == "LISTO":
            payload = {k: datos.get(k) for k in ("pedido_id", "codigo", "sede_id", "mesa_id", "mozo_id")}
            self._realtime.emitir("pedido_listo", payload, sala)
        self._realtime.emitir("pedido_mesa_actualizado", {"pedido_id": datos["pedido_id"], "estado": datos["estado"], "sede_id": datos["sede_id"]}, sala)

    def notificar_alerta_inventario(self, datos: dict[str, Any]) -> None:
        self._realtime.emitir(
            "alerta_inventario", datos, sala_admin_sede(datos["sede_id"])
        )

    def notificar_pedido_demorado(self, datos: dict[str, Any]) -> None:
        """Avisa solo al administrador de la sede del pedido demorado."""
        payload = {
            "pedido_id": datos["pedido_id"],
            "codigo": datos["codigo"],
            "sede_id": datos["sede_id"],
            "estado": datos["estado"],
            "umbral_min": datos["umbral_min"],
            "demora_min": datos["demora_min"],
            "alertado_at": datos["alertado_at"],
        }
        self._realtime.emitir("pedido_demorado", payload, sala_admin_sede(datos["sede_id"]))

    def notificar_pago_por_devolver(self, datos: dict[str, Any]) -> None:
        """V18: dinero cobrado sobre un pedido cancelado sin devolución automática; avisa al administrador de la sede."""
        payload = {k: datos[k] for k in ("pago_id", "pedido_id", "codigo", "sede_id", "monto", "metodo", "motivo")}
        self._realtime.emitir("pago_por_devolver", payload, sala_admin_sede(datos["sede_id"]))

    def notificar_pedido_vencido(self, datos: dict[str, Any]) -> None:
        """Conserva el aviso histórico de cancelación solo al seguimiento."""
        payload = {
            "pedido_id": datos["pedido_id"],
            "codigo": datos["codigo"],
            "estado": datos["estado"],
            "estado_pago": datos["estado_pago"],
        }
        self._realtime.emitir("pedido_actualizado", payload, sala_pedido(datos["pedido_id"]))
