"""Política pura de autorización de salas Socket.IO."""
from dataclasses import dataclass


ROLES_KDS = frozenset(("COCINA", "ADMIN_SEDE", "SUPER_ADMIN"))
ROLES_ALERTAS_INVENTARIO = frozenset(("ADMIN_SEDE", "SUPER_ADMIN"))
ROLES_SALON = frozenset(("MOZO", "ADMIN_SEDE"))


@dataclass(frozen=True, slots=True)
class ContextoRealtime:
    """Identidad mínima validada durante el handshake."""

    tipo: str
    usuario_id: int | None = None
    rol: str | None = None
    sede_id: int | None = None
    pedido_id: int | None = None
    reserva_id: int | None = None
    lista_espera_id: int | None = None

    @classmethod
    def invitado(cls, pedido_id: int) -> "ContextoRealtime":
        return cls(tipo="invitado", pedido_id=pedido_id)

    @classmethod
    def invitado_reserva(cls, reserva_id: int) -> "ContextoRealtime":
        """Invitado autenticado con el código y el token de UNA reserva (no sirve para pedidos)."""
        return cls(tipo="invitado_reserva", reserva_id=reserva_id)

    @classmethod
    def invitado_lista_espera(cls, lista_espera_id: int) -> "ContextoRealtime":
        """Invitado autenticado con el id y el token de UNA entrada de lista de espera."""
        return cls(tipo="invitado_lista_espera", lista_espera_id=lista_espera_id)

    @classmethod
    def usuario(cls, usuario_id: int, rol: str, sede_id: int | None) -> "ContextoRealtime":
        return cls(tipo="usuario", usuario_id=usuario_id, rol=rol, sede_id=sede_id)


@dataclass(frozen=True, slots=True)
class PedidoParaSala:
    """Vista mínima de un pedido requerida por la política de salas."""

    id: int
    sede_id: int
    usuario_id: int | None
    modalidad: str | None = None


def puede_seguir_pedido(contexto: ContextoRealtime | None, pedido: PedidoParaSala) -> bool:
    """Autoriza la sala de seguimiento de un pedido concreto."""
    if contexto is None:
        return False
    if contexto.tipo == "invitado":
        return contexto.pedido_id == pedido.id
    if contexto.tipo != "usuario":
        return False
    if contexto.rol == "SUPER_ADMIN":
        return True
    if contexto.rol in {"ADMIN_SEDE", "COCINA"}:
        return contexto.sede_id == pedido.sede_id
    if contexto.rol == "CLIENTE":
        return contexto.usuario_id == pedido.usuario_id
    if contexto.rol == "MOZO":
        return (pedido.modalidad == "RECOJO" and contexto.usuario_id is not None
                and contexto.usuario_id == pedido.usuario_id
                and contexto.sede_id == pedido.sede_id)
    return False


def puede_seguir_reserva(contexto: ContextoRealtime | None, reserva_id: int) -> bool:
    """RF-NOT-04: el invitado solo sigue la reserva de su propio token."""
    return (
        contexto is not None
        and contexto.tipo == "invitado_reserva"
        and contexto.reserva_id == reserva_id
    )


@dataclass(frozen=True, slots=True)
class EntradaParaSala:
    """Vista mínima de una entrada de lista de espera requerida por la política de salas."""

    id: int
    usuario_id: int | None


def puede_seguir_lista_espera(contexto: ContextoRealtime | None, entrada: EntradaParaSala) -> bool:
    """HU-38: solo el dueño (JWT del cliente) o el invitado con el token de ESA entrada."""
    if contexto is None:
        return False
    if contexto.tipo == "invitado_lista_espera":
        return entrada.usuario_id is None and contexto.lista_espera_id == entrada.id
    return (
        contexto.tipo == "usuario"
        and contexto.rol == "CLIENTE"
        and entrada.usuario_id is not None
        and contexto.usuario_id == entrada.usuario_id
    )


def puede_unirse_kds(contexto: ContextoRealtime | None, sede_id: int) -> bool:
    """Autoriza una sala del tablero de cocina de una sede."""
    if contexto is None or contexto.tipo != "usuario" or contexto.rol not in ROLES_KDS:
        return False
    return contexto.rol == "SUPER_ADMIN" or contexto.sede_id == sede_id


def puede_recibir_alertas_inventario(contexto: ContextoRealtime | None, sede_id: int) -> bool:
    """Autoriza alertas de inventario únicamente al administrador de sede."""
    if (
        contexto is None
        or contexto.tipo != "usuario"
        or contexto.rol not in ROLES_ALERTAS_INVENTARIO
    ):
        return False
    return contexto.rol == "SUPER_ADMIN" or contexto.sede_id == sede_id


def puede_unirse_salon(contexto: ContextoRealtime | None, sede_id: int) -> bool:
    """Autoriza la sala de salón: Mozos y Administrador, solo de su propia sede (RN-24)."""
    if contexto is None or contexto.tipo != "usuario" or contexto.rol not in ROLES_SALON:
        return False
    return contexto.sede_id == sede_id


def puede_unirse_a_su_cuenta(contexto: ContextoRealtime | None) -> bool:
    """Un cliente registrado solo escucha su propia sala; el invitado no tiene (RN-13)."""
    return (
        contexto is not None and contexto.tipo == "usuario" and contexto.rol == "CLIENTE"
        and contexto.usuario_id is not None
    )


def puede_unirse_reportes_personales(contexto: ContextoRealtime | None) -> bool:
    """HU-50: quien pidió una exportación recibe solo su aviso privado."""
    return (
        contexto is not None
        and contexto.tipo == "usuario"
        and contexto.usuario_id is not None
        and contexto.rol in {"SUPER_ADMIN", "ADMIN_SEDE"}
    )


def sala_usuario(usuario_id: int) -> str:
    return f"usuario_{usuario_id}"


def sala_reserva(reserva_id: int) -> str:
    return f"reserva_{reserva_id}"


def sala_lista_espera(entrada_id: int) -> str:
    return f"lista_espera_{entrada_id}"


def sala_mozo(sede_id: int) -> str:
    return f"mozo_sede_{sede_id}"


def sala_pedido(pedido_id: int) -> str:
    return f"pedido_{pedido_id}"


def sala_kds(sede_id: int) -> str:
    return f"kds_sede_{sede_id}"


def sala_admin_sede(sede_id: int) -> str:
    return f"admin_sede_{sede_id}"
