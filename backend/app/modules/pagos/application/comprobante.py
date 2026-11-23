"""Casos de uso del comprobante digital de pago (HU-29, RF-PAG-05, RF-NOT-03)."""
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable, Protocol

from app.core.application import Clock
from app.core.domain.tiempo import a_columna
from app.modules.pagos.domain.comprobante import (
    Comprobante,
    ErrorComprobante,
    construir_comprobante,
    mensaje_correo,
    mensaje_reembolso,
    numero_comprobante,
)


@dataclass(frozen=True)
class CredencialesPedido:
    """Quién pide el comprobante: JWT (usuario, rol, sede) o token de seguimiento de un invitado."""

    usuario_id: int | None = None
    rol: str | None = None
    sede_id: int | None = None
    token_seguimiento: str | None = None


@dataclass(frozen=True)
class AdjuntoCorreo:
    nombre: str
    contenido: bytes
    tipo: str = "application/pdf"


class ErrorEnvioCorreo(Exception):
    """El proveedor de correo no pudo enviar el mensaje (la tarea se reintenta)."""


class EnviadorCorreo(Protocol):
    """Puerto de salida de correo; los adaptadores se eligen con MAIL_BACKEND."""

    def enviar(self, destinatario: str, asunto: str, cuerpo: str, adjunto: AdjuntoCorreo | None = None) -> None: ...


class GeneradorPdf(Protocol):
    def generar(self, comprobante: Comprobante) -> bytes: ...


class RepositorioComprobantes(Protocol):
    def transaccion(self) -> AbstractContextManager[None]:
        """Transacción nueva: confirma al salir y revierte si hay excepción."""

    def pago_comprobable_de_pedido(self, pedido_id: int) -> dict[str, Any] | None:
        """Pago CONFIRMADO o REEMBOLSADO comprobable (ONLINE a distancia o PRESENCIAL en mesa), o None."""

    def asignar_numero(self, pago_id: int, numero: str) -> str:
        """Fija el número solo si falta (UPDATE condicional) y devuelve el definitivo."""

    def datos_del_pago(self, pago_id: int) -> dict[str, Any] | None:
        """Datos planos para construir el comprobante (con pedido, sede y líneas)."""

    def bloquear_para_envio(self, pago_id: int) -> dict[str, Any] | None:
        """SELECT ... FOR UPDATE del pago con canal, estado, marca de envío y correo destino."""

    def marcar_enviado(self, pago_id: int, instante: datetime) -> None: ...


# (pedido_id, credenciales) -> ¿puede ver ese pedido? Reutiliza la autorización de seguimiento de Pedidos.
AutorizadorPedido = Callable[[int, CredencialesPedido], bool]


@dataclass(slots=True)
class ServicioComprobantes:
    repositorio: RepositorioComprobantes
    autorizador: AutorizadorPedido
    generador_pdf: GeneradorPdf
    enviador: EnviadorCorreo
    clock: Clock

    # --- lectura -----------------------------------------------------------------------------
    def obtener(self, pedido_id: int, credenciales: CredencialesPedido) -> Comprobante:
        """404 uniforme si el pedido es ajeno, no existe o no tiene un pago comprobable (online o presencial)."""
        if not self.autorizador(pedido_id, credenciales):
            raise ErrorComprobante()
        pago = self.repositorio.pago_comprobable_de_pedido(pedido_id)
        if pago is None:
            raise ErrorComprobante()
        return self._comprobante_del_pago(pago)

    def obtener_pdf(self, pedido_id: int, credenciales: CredencialesPedido) -> tuple[str, bytes]:
        comprobante = self.obtener(pedido_id, credenciales)
        return comprobante.nombre_archivo(), self.generador_pdf.generar(comprobante)

    # --- envío por correo (tarea en segundo plano) ------------------------------------------
    def enviar_por_correo(self, pago_id: int) -> str:
        """Envía el comprobante una vez (al menos una vez). Devuelve 'enviado' o 'omitido: motivo'.

        Bloquea la fila del pago; si ya está marcada no envía. Si el envío falla lanza ErrorEnvioCorreo
        (la tarea se reintenta) y no marca nada. Si el envío tiene éxito y la marca falla, un reintento
        puede duplicar el correo: la garantía es «al menos una vez».
        """
        with self.repositorio.transaccion():
            pago = self.repositorio.bloquear_para_envio(pago_id)
            if (
                pago is None
                or pago["canal"] != "ONLINE"
                or pago["estado"] != "CONFIRMADO"
                or pago["modalidad"] == "EN_MESA"
            ):
                return "omitido: el pago no es un pago online confirmado de un pedido a distancia"
            if pago["comprobante_enviado_at"] is not None:
                return "omitido: ya enviado"
            if not pago["destinatario"]:
                return "omitido: el pedido no tiene correo"
            datos = self.repositorio.datos_del_pago(pago_id)
            if datos is None:
                return "omitido: el pago no existe"
            datos["numero"] = self._asegurar_numero(pago_id, datos)
            comprobante = construir_comprobante(datos)
            asunto, cuerpo = mensaje_correo(comprobante)
            adjunto = AdjuntoCorreo(comprobante.nombre_archivo(), self.generador_pdf.generar(comprobante))
            self.enviador.enviar(pago["destinatario"], asunto, cuerpo, adjunto)
            self.repositorio.marcar_enviado(pago_id, a_columna(self.clock.now()))
        return "enviado"

    def enviar_correo_reembolso(self, pago_id: int) -> str:
        """Confirma al cliente un reembolso ya registrado (RF-PAG-06). Devuelve 'enviado' o 'omitido: motivo'.

        Sin marca de envío (no hay columna ni migración): si el proveedor falla lanza ErrorEnvioCorreo y la tarea
        se reintenta; el correo solo se repetiría si el envío tuvo éxito y la tarea fallara después.
        """
        with self.repositorio.transaccion():
            pago = self.repositorio.bloquear_para_envio(pago_id)
            if pago is None or pago["canal"] != "ONLINE" or pago["estado"] != "REEMBOLSADO":
                return "omitido: el pago no es un pago online reembolsado"
            if not pago["destinatario"]:
                return "omitido: el pedido no tiene correo"
            datos = self.repositorio.datos_del_pago(pago_id)
            if datos is None:
                return "omitido: el pago no existe"
            datos["numero"] = self._asegurar_numero(pago_id, datos)
            asunto, cuerpo = mensaje_reembolso(construir_comprobante(datos))
            self.enviador.enviar(pago["destinatario"], asunto, cuerpo)
        return "enviado"

    # --- internos -----------------------------------------------------------------------------
    def _comprobante_del_pago(self, pago: dict[str, Any]) -> Comprobante:
        pago_id = pago["id"]
        datos = self.repositorio.datos_del_pago(pago_id)
        if datos is None:
            raise ErrorComprobante()
        if not datos.get("numero"):
            # Pagos confirmados antes de HU-29: el número se asigna al pedir el comprobante.
            with self.repositorio.transaccion():
                datos["numero"] = self._asegurar_numero(pago_id, datos)
        return construir_comprobante(datos)

    def _asegurar_numero(self, pago_id: int, datos: dict[str, Any]) -> str:
        if datos.get("numero"):
            return datos["numero"]
        referencia = datos["fecha_pago"]
        return self.repositorio.asignar_numero(pago_id, numero_comprobante(pago_id, referencia))
