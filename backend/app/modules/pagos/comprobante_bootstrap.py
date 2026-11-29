"""Composition root del comprobante digital de pago (HU-29): único lugar que conoce Flask y SQLAlchemy."""
import logging

from flask import current_app

from app.core.events import subscribe
from app.extensions import db
from app.bootstrap import build_core_dependencies
from app.modules.pagos.application.comprobante import CredencialesPedido, ServicioComprobantes
from app.modules.pagos.infrastructure.comprobante_pdf import GeneradorPdfFpdf
from app.modules.pagos.infrastructure.comprobante_repository import SqlAlchemyRepositorioComprobantes
from app.modules.pagos.infrastructure.cola import EncoladorMemoria, EncoladorNulo, EncoladorRq
from app.modules.pagos.infrastructure.correo import (
    EnviadorCorreoArchivo,
    EnviadorCorreoMemoria,
    EnviadorCorreoSmtp,
)

logger = logging.getLogger(__name__)
ROLES_QUE_VEN_COMPROBANTE = ("CLIENTE", "ADMIN_SEDE", "SUPER_ADMIN", "MOZO")  # COCINA y demás: 404 uniforme


def _autorizar(pedido_id: int, credenciales: CredencialesPedido) -> bool:
    """Reutiliza la autorización de seguimiento de Pedidos (dueño, token de invitado, staff de la sede)."""
    from app.models.pedido import Pedido
    from app.modules.pedidos.infrastructure.operaciones import _autorizar_seguimiento_pedido
    from app.utils.exceptions import ServiceError

    if credenciales.usuario_id is not None and credenciales.rol not in ROLES_QUE_VEN_COMPROBANTE:
        return False
    pedido = db.session.get(Pedido, pedido_id)
    if pedido is None:
        return False
    if credenciales.rol == "MOZO":
        # El mozo solo ve los cobros presenciales (pedidos en mesa) de su propia sede (RF-PAG-07).
        return (
            credenciales.sede_id is not None
            and pedido.sede_id == credenciales.sede_id
            and pedido.modalidad == "EN_MESA"
        )
    try:
        _autorizar_seguimiento_pedido(
            pedido,
            usuario_id=credenciales.usuario_id,
            rol=credenciales.rol,
            sede_id=credenciales.sede_id,
            token_seguimiento=credenciales.token_seguimiento,
        )
    except ServiceError:
        return False
    return True


def obtener_enviador_correo():
    """Adaptador de correo según MAIL_BACKEND; se crea una vez por aplicación."""
    extensiones = current_app.extensions
    if "enviador_correo" not in extensiones:
        config = current_app.config
        modo = (config.get("MAIL_BACKEND") or "archivo").lower()
        if modo == "memoria":
            enviador = EnviadorCorreoMemoria()
        elif modo == "smtp":
            enviador = EnviadorCorreoSmtp(
                host=config["MAIL_SMTP_HOST"], puerto=config["MAIL_SMTP_PORT"],
                usuario=config.get("MAIL_SMTP_USER"), clave=config.get("MAIL_SMTP_PASSWORD"),
                usar_tls=config.get("MAIL_SMTP_TLS", True), remitente=config["MAIL_FROM"],
            )
        elif modo == "archivo":
            enviador = EnviadorCorreoArchivo(
                config["MAIL_ARCHIVO_DIR"], config["MAIL_ARCHIVO_MAX"], config["MAIL_FROM"]
            )
        else:
            raise RuntimeError(f"MAIL_BACKEND desconocido: {modo!r} (use archivo, smtp o memoria).")
        extensiones["enviador_correo"] = enviador
    return extensiones["enviador_correo"]


def obtener_encolador():
    """Pruebas: en memoria. Local con USE_FAKE_REDIS: nulo (sin Redis ni worker el correo no sale). Si no: RQ."""
    extensiones = current_app.extensions
    if "comprobante_encolador" not in extensiones:
        config = current_app.config
        if config.get("TESTING"):
            encolador = EncoladorMemoria()
        elif config.get("USE_FAKE_REDIS"):
            encolador = EncoladorNulo()
        else:
            encolador = EncoladorRq(config["REDIS_URL"])
        extensiones["comprobante_encolador"] = encolador
    return extensiones["comprobante_encolador"]


def crear_servicio_comprobantes() -> ServicioComprobantes:
    return ServicioComprobantes(
        repositorio=SqlAlchemyRepositorioComprobantes(db.session),
        autorizador=_autorizar,
        generador_pdf=GeneradorPdfFpdf(),
        enviador=obtener_enviador_correo(),
        clock=build_core_dependencies().clock,
    )


def _encolar_comprobante(datos: dict) -> None:
    """Suscriptor de `pago_confirmado` (se publica tras el commit). Nunca propaga un fallo."""
    pago_id = datos.get("pago_id")
    if not pago_id:
        return
    try:
        obtener_encolador().encolar_envio_comprobante(int(pago_id))
    except Exception as error:  # noqa: BLE001
        logger.error("Falló el encolado del comprobante (%s).", type(error).__name__)


def _encolar_correo_reembolso(datos: dict) -> None:
    """Suscriptor de `pago_reembolsado` (se publica tras el commit). Nunca propaga un fallo."""
    pago_id = datos.get("pago_id")
    if not pago_id:
        return
    try:
        obtener_encolador().encolar_correo_reembolso(int(pago_id))
    except Exception as error:  # noqa: BLE001
        logger.error("Falló el encolado del correo de reembolso (%s).", type(error).__name__)


def registrar_suscriptores() -> None:
    subscribe("pago_confirmado", _encolar_comprobante)
    subscribe("pago_reembolsado", _encolar_correo_reembolso)
