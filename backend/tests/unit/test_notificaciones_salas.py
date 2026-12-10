"""Política de salas de Notificaciones sin Flask, base de datos ni Socket.IO."""
from app.modules.notificaciones.application.service import ServicioNotificaciones
from app.modules.notificaciones.domain.salas import ContextoRealtime, PedidoParaSala


class AutenticadorFalso:
    def autenticar_jwt(self, _token):
        return None

    def autenticar_invitado(self, _codigo, _token):
        return None


class PedidosFalsos:
    def __init__(self, *pedidos):
        self.pedidos = {pedido.id: pedido for pedido in pedidos}

    def obtener_pedido_para_sala(self, pedido_id):
        return self.pedidos.get(pedido_id)

    def obtener_pedido_para_kds(self, _pedido_id):
        return None


class RealtimeFalso:
    def emitir(self, *_args):
        pass


def _servicio(*pedidos):
    return ServicioNotificaciones(AutenticadorFalso(), PedidosFalsos(*pedidos), RealtimeFalso())


def test_invitado_solo_puede_seguir_el_pedido_del_token_de_seguimiento():
    propio = PedidoParaSala(id=10, sede_id=1, usuario_id=None)
    ajeno = PedidoParaSala(id=11, sede_id=1, usuario_id=None)
    servicio = _servicio(propio, ajeno)
    invitado = ContextoRealtime.invitado(propio.id)

    assert servicio.pedido_autorizado(invitado, propio.id) == propio
    assert servicio.pedido_autorizado(invitado, ajeno.id) is None


def test_cliente_solo_puede_seguir_sus_propios_pedidos():
    propio = PedidoParaSala(id=10, sede_id=1, usuario_id=7)
    ajeno = PedidoParaSala(id=11, sede_id=1, usuario_id=8)
    servicio = _servicio(propio, ajeno)
    cliente = ContextoRealtime.usuario(7, "CLIENTE", None)

    assert servicio.pedido_autorizado(cliente, propio.id) == propio
    assert servicio.pedido_autorizado(cliente, ajeno.id) is None


def test_personal_de_sede_no_accede_a_pedidos_ni_kds_de_otra_sede():
    pedido_local = PedidoParaSala(id=10, sede_id=1, usuario_id=None)
    pedido_ajeno = PedidoParaSala(id=11, sede_id=2, usuario_id=None)
    servicio = _servicio(pedido_local, pedido_ajeno)
    cocina = ContextoRealtime.usuario(4, "COCINA", 1)
    admin = ContextoRealtime.usuario(5, "ADMIN_SEDE", 1)

    assert servicio.pedido_autorizado(cocina, pedido_local.id) == pedido_local
    assert servicio.pedido_autorizado(cocina, pedido_ajeno.id) is None
    assert servicio.kds_autorizado(cocina, 1) is True
    assert servicio.kds_autorizado(cocina, 2) is False
    assert servicio.alertas_inventario_autorizadas(admin, 1) is True
    assert servicio.alertas_inventario_autorizadas(admin, 2) is False


def test_mozo_solo_puede_seguir_su_recojo_en_su_sede():
    propio = PedidoParaSala(id=10, sede_id=1, usuario_id=7, modalidad="RECOJO")
    ajeno = PedidoParaSala(id=11, sede_id=1, usuario_id=8, modalidad="RECOJO")
    otra_sede = PedidoParaSala(id=12, sede_id=2, usuario_id=7, modalidad="RECOJO")
    delivery = PedidoParaSala(id=13, sede_id=1, usuario_id=7, modalidad="DELIVERY")
    servicio = _servicio(propio, ajeno, otra_sede, delivery)
    mozo = ContextoRealtime.usuario(7, "MOZO", 1)

    assert servicio.pedido_autorizado(mozo, propio.id) == propio
    assert all(servicio.pedido_autorizado(mozo, pedido.id) is None for pedido in (ajeno, otra_sede, delivery))
    assert servicio.kds_autorizado(mozo, 1) is False


def test_super_admin_puede_acceder_a_cualquier_sede_y_pedido():
    pedido = PedidoParaSala(id=10, sede_id=2, usuario_id=7)
    servicio = _servicio(pedido)
    super_admin = ContextoRealtime.usuario(1, "SUPER_ADMIN", None)

    assert servicio.pedido_autorizado(super_admin, pedido.id) == pedido
    assert servicio.kds_autorizado(super_admin, 2) is True
    assert servicio.alertas_inventario_autorizadas(super_admin, 2) is True


def test_pedido_demorado_se_emite_solo_a_la_sala_del_admin_de_su_sede():
    emitidos = []

    class Publicador:
        def emitir(self, evento, datos, sala):
            emitidos.append((evento, datos, sala))

    servicio = ServicioNotificaciones(AutenticadorFalso(), PedidosFalsos(), Publicador())
    servicio.notificar_pedido_demorado(
        {"pedido_id": 9, "codigo": "RA-9", "sede_id": 3, "estado": "LISTO", "umbral_min": 15,
         "demora_min": 22, "alertado_at": "2026-11-06T14:00:00", "dato_interno": "no sale"}
    )

    assert [(e[0], e[2]) for e in emitidos] == [("pedido_demorado", "admin_sede_3")]
    assert "dato_interno" not in emitidos[0][1]
