"""Casos de uso de creación, webhook y conciliación de pagos."""
import logging
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from typing import Any, Callable

from app.core.domain.tiempo import a_columna
from app.core.application import Clock
from app.modules.pagos.domain import EstadoPago

from .confirmation import ConfirmarPagoVerificado, coincide_identidad
from .ports import (
    PagoGatewayError,
    PagoGatewayNoConfigurada,
    PagosUnitOfWorkFactory,
)
from .workflow_ports import LimitadorFrecuencia

EMAIL_POR_DEFECTO = "cliente@raizandina.pe"
MINUTOS_ESPERA_CONCILIACION = 5
SEGUNDOS_ENTRE_CONSULTAS_PEDIDO = 5
LARGO_MAXIMO_EVENTO = 80  # columnas de webhook_eventos
LARGO_MAXIMO_TIPO = 60

logger = logging.getLogger(__name__)


class ErrorCasoUsoPago(Exception):
    """Error de aplicación traducible por la capa de presentación."""

    def __init__(self, mensaje: str, status_code: int, campo: str | None = None, codigo: str | None = None) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.status_code = status_code
        self.campo = campo
        self.codigo = codigo


@dataclass(slots=True)
class PagosApplicationService:
    """Orquesta Pagos a través de puertos de repositorio y pasarela.

    Ninguna operación de esta clase conoce Flask, SQLAlchemy, Mercado Pago ni
    los modelos heredados. El proveedor ya entrega respuestas normalizadas y
    las escrituras entran por la misma UoW del módulo.
    """

    uow_factory: PagosUnitOfWorkFactory
    gateway_provider: Callable[[], Any]
    clock: Clock
    max_intentos_conciliacion: int
    limitador: LimitadorFrecuencia | None = None

    def _autorizar_pago(self, pedido, usuario_id, token_seguimiento):
        if pedido is None:
            raise ErrorCasoUsoPago("Pedido no encontrado.", 404, codigo="PEDIDO_NO_ENCONTRADO")
        if pedido.usuario_id is None:
            if usuario_id is not None or not pedido.validar_token_seguimiento(token_seguimiento):
                raise ErrorCasoUsoPago("Pedido no encontrado.", 404, codigo="PEDIDO_NO_ENCONTRADO")
        elif pedido.usuario_id != usuario_id:
            raise ErrorCasoUsoPago("No tiene permiso para pagar este pedido.", 403, codigo="PAGO_NO_AUTORIZADO")

    def _es_pagable(self, uow, pedido):
        limite = pedido.created_at + timedelta(minutes=uow.pedidos.plazo_pago_minutos())
        return (pedido.modalidad in ("RECOJO", "DELIVERY") and pedido.estado == "RECIBIDO"
                and pedido.estado_pago == "PENDIENTE" and a_columna(self.clock.now()) < limite)

    def crear_intento_pago(
        self, pedido_id: int, datos: dict[str, Any], usuario_id: int | None = None,
        token_seguimiento: str | None = None,
    ) -> dict[str, Any]:
        """Reserva un intento durable antes de llamar a la pasarela, sin guardar tokens de pago."""
        with self.uow_factory() as uow:
            uow.rollback()
            pedido = uow.pedidos.obtener_para_cobro(pedido_id)
            self._autorizar_pago(pedido, usuario_id, token_seguimiento)
            if not self._es_pagable(uow, pedido):
                raise ErrorCasoUsoPago("Este pedido no admite nuevos pagos en línea.", 409, codigo="PEDIDO_NO_PAGABLE")
            activo = uow.pagos.pendiente_del_pedido(pedido_id)
            if activo:
                resultado = uow.pagos.serializar(activo)
                uow.rollback()
                return resultado
            inventario = getattr(uow, "inventario", None)
            if inventario is not None and not inventario.verificar_disponibilidad_pedido(pedido).get("disponible", True):
                raise ErrorCasoUsoPago("No hay stock disponible para completar este pedido.", 409, codigo="STOCK_INSUFICIENTE")

            monto = Decimal(str(pedido.total)).quantize(Decimal("0.01"))
            email, codigo, metodo = self._email_cliente(uow, pedido), pedido.codigo, datos["metodo"]
            pago = uow.pagos.crear_intento(
                pedido_id=pedido.id, metodo=metodo, monto=monto, mp_payment_id=None,
                exitoso=None, codigo_error="verificando_pasarela",
            )
            intento_id = pago.id
            uow.commit()

        try:
            resultado = self.gateway_provider().crear_pago(
                monto=monto, metodo=metodo, token_o_dato=datos.get("token_pago"),
                descripcion=f"Pedido {codigo}", referencia_externa=codigo, email=email, intento_id=intento_id,
            )
        except PagoGatewayNoConfigurada as error:
            self._registrar_respuesta(intento_id, {"exitoso": False, "codigo_error": "pasarela_no_configurada"})
            raise ErrorCasoUsoPago(str(error), 503, codigo="PASARELA_NO_CONFIGURADA") from error
        except PagoGatewayError:
            return self._registrar_respuesta(intento_id, {})
        return self._registrar_respuesta(intento_id, resultado)

    def _registrar_respuesta(self, intento_id, resultado):
        with self.uow_factory() as uow:
            pago = uow.pagos.obtener_por_id_para_actualizar(intento_id)
            if pago.estado == "PENDIENTE":
                if resultado.get("id") and pago.mp_payment_id is None:
                    pago.mp_payment_id = str(resultado["id"])
                    pago.codigo_error = None
                if resultado.get("exitoso") is False and pago.mp_payment_id in (None, str(resultado.get("id"))):
                    pago.estado = "FALLIDO"
                    pago.codigo_error = (resultado.get("codigo_error") or "error_pasarela_pago")[:60]
            respuesta = uow.pagos.serializar(pago)
            vigente = pago.estado == "PENDIENTE" and self._es_pagable(uow, pago.pedido)
            if vigente and pago.metodo == "PAGOEFECTIVO" and resultado.get("instrucciones"):
                respuesta["instrucciones_pago"] = resultado["instrucciones"]
            uow.commit()
            return respuesta

    def instrucciones_pendientes(self, pedido_id, usuario_id=None, token_seguimiento=None):
        with self.uow_factory() as uow:
            pedido = uow.pedidos.obtener(pedido_id)
            self._autorizar_pago(pedido, usuario_id, token_seguimiento)
            pago = uow.pagos.pendiente_del_pedido(pedido_id)
            if not self._es_pagable(uow, pedido) or not pago or pago.metodo != "PAGOEFECTIVO":
                raise ErrorCasoUsoPago("El pedido no tiene un ticket pendiente vigente.", 404, codigo="TICKET_NO_DISPONIBLE")
            externo, intento, codigo = pago.mp_payment_id, pago.id, pedido.codigo
            uow.rollback()

        if self.limitador and not self.limitador.permitir(f"pagos:ticket:{pedido_id}", SEGUNDOS_ENTRE_CONSULTAS_PEDIDO):
            raise ErrorCasoUsoPago("Espera unos segundos antes de consultar el ticket.", 429, codigo="CONSULTA_FRECUENTE")
        try:
            resultado = self._consultar_intento(externo or (codigo, intento))
        except PagoGatewayError as error:
            raise ErrorCasoUsoPago("No se pudo consultar el ticket. Inténtalo de nuevo.", 502, codigo="TICKET_NO_VERIFICABLE") from error
        if resultado and resultado.get("encontrado"):
            externo = resultado.get("id") or externo
            if externo:
                ConfirmarPagoVerificado(self.uow_factory, self.clock).ejecutar(externo, resultado)
        with self.uow_factory() as uow:
            pedido = uow.pedidos.obtener(pedido_id)
            pago = uow.pagos.pendiente_del_pedido(pedido_id)
            instrucciones = (
                resultado.get("instrucciones") if resultado and resultado.get("encontrado")
                and pago and externo and pago.mp_payment_id == externo
                and coincide_identidad(pago, resultado) and self._es_pagable(uow, pedido) else None
            )
            uow.rollback()
        return {"instrucciones_pago": instrucciones}

    def _consultar_intento(self, referencia):
        pasarela = self.gateway_provider()
        if isinstance(referencia, str):
            resultado = pasarela.consultar_pago(referencia)
            if resultado and resultado.get("id") is not None and str(resultado["id"]) != referencia:
                return None
            return resultado
        buscar = getattr(pasarela, "buscar_intento", None)
        resultado = buscar(*referencia) if buscar else None
        if resultado and str((resultado.get("identidad") or {}).get("intento")) == str(referencia[1]):
            return resultado
        return None

    def procesar_webhook_mercadopago(
        self,
        payload: dict[str, Any],
        headers: Any = None,
        data_id_consulta: str | None = None,
    ) -> dict[str, Any]:
        """Verifica firma y proveedor antes de usar la transición común.

        Nada se persiste antes de validar la firma, para que un aviso falso no
        ocupe el id de uno legítimo. Solo se descarta como duplicado un evento
        ya aplicado hasta un estado final: cualquier fallo anterior admite el
        reintento de Mercado Pago, y `ConfirmarPagoVerificado` evita repetir
        efectos.
        """
        if not isinstance(payload, dict) or not payload.get("id"):
            raise ErrorCasoUsoPago(
                "El payload del webhook no trae un id de evento.", 400
            )
        evento_id = str(payload["id"])
        if len(evento_id) > LARGO_MAXIMO_EVENTO:
            raise ErrorCasoUsoPago("El id del evento del webhook no es válido.", 400)
        tipo = str(payload.get("type") or payload.get("action") or "desconocido")[:LARGO_MAXIMO_TIPO]

        data_id = self._data_id_notificado(payload, data_id_consulta)
        x_signature = headers.get("x-signature") if headers else None
        x_request_id = headers.get("x-request-id") if headers else None
        pasarela = self.gateway_provider()
        firma_valida = bool(data_id) and pasarela.verificar_webhook(
            x_signature=x_signature,
            x_request_id=x_request_id,
            data_id=data_id,
        )
        if not firma_valida:
            logger.warning("Webhook de Mercado Pago rechazado: firma ausente o inválida.")
            raise ErrorCasoUsoPago("Webhook no verificable — rechazado.", 401)

        # El id del evento no va firmado: solo es duplicado si además coincide el pago.
        with self.uow_factory() as uow:
            evento = uow.webhooks.obtener(evento_id)
            ya_aplicado = bool(
                evento and evento.procesado and self._es_del_pago(evento, data_id)
            )
            uow.rollback()
        if ya_aplicado:
            return {"message": "Evento ya procesado.", "duplicado": True}

        # El evento queda sin procesar hasta aplicar un resultado final.
        self._registrar_evento_webhook(evento_id, tipo, payload, data_id)
        try:
            verificacion = pasarela.consultar_pago(data_id)
        except (PagoGatewayNoConfigurada, PagoGatewayError) as error:
            mensaje = "Mercado Pago no está disponible para verificar el pago."
            self._actualizar_evento_webhook(evento_id, data_id, procesado=False, error=mensaje)
            raise ErrorCasoUsoPago(mensaje + " Reintente más tarde.", 503) from error

        if not verificacion or not verificacion.get("encontrado"):
            self._actualizar_evento_webhook(
                evento_id,
                data_id,
                procesado=False,
                error="No se pudo verificar el pago contra la API de Mercado Pago.",
            )
            raise ErrorCasoUsoPago("Webhook no verificable — rechazado.", 401)

        resultado = ConfirmarPagoVerificado(self.uow_factory, self.clock).ejecutar(
            data_id, verificacion
        )
        if not resultado["encontrado"]:
            self._actualizar_evento_webhook(
                evento_id,
                data_id,
                procesado=False,
                error=f"No existe un pago con ese id de Mercado Pago ({data_id}).",
            )
            return {
                "message": "Evento registrado, pero no corresponde a ningún pago conocido."
            }

        self._actualizar_evento_webhook(
            evento_id, data_id, procesado=resultado["estado"] != EstadoPago.PENDIENTE
        )
        return {
            "message": "Evento procesado.",
            "pago_id": resultado["pago_id"],
            "estado": resultado["estado"],
        }

    def conciliar_pagos_pendientes(self) -> dict[str, int]:
        """Resuelve intentos pendientes con la misma confirmación del webhook."""
        ahora = a_columna(self.clock.now())
        limite = ahora - timedelta(minutes=MINUTOS_ESPERA_CONCILIACION)
        with self.uow_factory() as uow:
            pago_ids = uow.pagos.listar_pendientes_para_conciliar(
                limite, self.max_intentos_conciliacion
            )
            uow.rollback()

        resultado = {
            "evaluados": 0,
            "confirmados": 0,
            "rechazados": 0,
            "pendientes": 0,
            "errores": 0,
        }
        for pago_id in pago_ids:
            mp_payment_id = self.reclamar_pago_para_conciliacion(pago_id, limite)
            if not mp_payment_id:
                continue
            resultado["evaluados"] += 1
            try:
                verificacion = self._consultar_intento(mp_payment_id)
            except (PagoGatewayNoConfigurada, PagoGatewayError):
                self.registrar_resultado_no_verificable(
                    pago_id, "error_conciliacion_pasarela"
                )
                resultado["errores"] += 1
                continue

            if not verificacion or not verificacion.get("encontrado"):
                self.registrar_resultado_no_verificable(
                    pago_id, "pago_no_encontrado_pasarela"
                )
                resultado["errores"] += 1
                continue

            externo = verificacion.get("id") or (mp_payment_id if isinstance(mp_payment_id, str) else None)
            if not externo:
                resultado["errores"] += 1
                continue
            aplicado = ConfirmarPagoVerificado(self.uow_factory, self.clock).ejecutar(externo, verificacion)
            if aplicado.get("estado") == "CONFIRMADO" and not aplicado.get("idempotente"):
                resultado["confirmados"] += 1
            elif aplicado.get("estado") == "FALLIDO":
                resultado["rechazados"] += 1
            else:
                resultado["pendientes"] += 1
        return resultado

    def conciliar_pedido_bajo_demanda(self, codigo_pedido: str) -> dict[str, Any]:
        """Respaldo del webhook: consulta a la pasarela el pago pendiente de un pedido y aplica la confirmación común.

        Nunca lanza por fallos del proveedor: si no responde, el pedido sigue pendiente. La idempotencia la da
        `ConfirmarPagoVerificado` (bloqueo + estado persistido), así que un webhook simultáneo no duplica nada.
        """
        with self.uow_factory() as uow:
            intento = uow.pagos.intento_pendiente_por_codigo(codigo_pedido)
            mp_payment_id = (intento.mp_payment_id or (codigo_pedido, intento.id)) if intento else None
            uow.rollback()
        if not mp_payment_id:
            return {"consultado": False, "motivo": "sin_pago_pendiente", "cambio": False}

        if self.limitador is not None and not self.limitador.permitir(
            f"pagos:conciliacion:{codigo_pedido}", SEGUNDOS_ENTRE_CONSULTAS_PEDIDO
        ):
            return {"consultado": False, "motivo": "limite_frecuencia", "cambio": False}

        try:
            verificacion = self._consultar_intento(mp_payment_id)
        except (PagoGatewayNoConfigurada, PagoGatewayError):
            return {"consultado": False, "motivo": "pasarela_no_disponible", "cambio": False}
        if not verificacion or not verificacion.get("encontrado"):
            return {"consultado": True, "estado": "PENDIENTE", "cambio": False}

        externo = verificacion.get("id") or (mp_payment_id if isinstance(mp_payment_id, str) else None)
        if not externo:
            return {"consultado": True, "estado": "PENDIENTE", "cambio": False}
        aplicado = ConfirmarPagoVerificado(self.uow_factory, self.clock).ejecutar(externo, verificacion)
        estado = aplicado.get("estado")
        return {
            "consultado": True,
            "estado": estado,
            "cambio": bool(
                aplicado.get("encontrado")
                and estado in ("CONFIRMADO", "FALLIDO")
                and not aplicado.get("idempotente")
            ),
        }

    def reclamar_pago_para_conciliacion(self, pago_id: int, limite) -> str | tuple[str, int] | None:
        """Reserva un intento bajo bloqueo antes de consultar al proveedor."""
        with self.uow_factory() as uow:
            pago = uow.pagos.obtener_por_id_para_actualizar(pago_id)
            if (
                pago is None
                or pago.estado != "PENDIENTE"
                or pago.created_at > limite
                or pago.intentos_conciliacion >= self.max_intentos_conciliacion
            ):
                uow.rollback()
                return None
            pago.intentos_conciliacion += 1
            mp_payment_id = pago.mp_payment_id or (pago.pedido.codigo, pago.id)
            uow.commit()
            return mp_payment_id

    def registrar_resultado_no_verificable(self, pago_id: int, codigo_error: str) -> None:
        """Guarda el error sin sacar un pago pendiente del ciclo de reintentos."""
        with self.uow_factory() as uow:
            pago = uow.pagos.obtener_por_id_para_actualizar(pago_id)
            if pago and pago.estado == "PENDIENTE" and pago.mp_payment_id:
                pago.codigo_error = codigo_error[:60]
            uow.commit()

    def _email_cliente(self, uow, pedido) -> str:
        if pedido.invitado_email:
            return pedido.invitado_email
        if pedido.usuario_id:
            usuario = uow.usuarios.obtener(pedido.usuario_id)
            if usuario and usuario.email:
                return usuario.email
        return EMAIL_POR_DEFECTO

    @staticmethod
    def _data_id_notificado(payload: dict[str, Any], data_id_consulta: str | None) -> str | None:
        """Id del pago que cubre la firma: el parámetro `data.id` de la URL o, si no llegó, el del cuerpo."""
        datos = payload.get("data")
        del_cuerpo = datos.get("id") if isinstance(datos, dict) else None
        if data_id_consulta and del_cuerpo and str(data_id_consulta) != str(del_cuerpo):
            logger.warning("Webhook de Mercado Pago rechazado: data.id contradictorio.")
            raise ErrorCasoUsoPago("Webhook no verificable — rechazado.", 401)
        elegido = data_id_consulta or del_cuerpo
        return str(elegido) if elegido else None

    @staticmethod
    def _es_del_pago(evento: Any, data_id: str) -> bool:
        datos = (evento.payload or {}).get("data")
        return isinstance(datos, dict) and str(datos.get("id")) == data_id

    def _registrar_evento_webhook(
        self, evento_id: str, tipo: str, payload: dict[str, Any], data_id: str
    ) -> None:
        """Registra el aviso con el id firmado; si el evento ya existe, lo conserva."""
        datos = payload.get("data")
        datos = datos if isinstance(datos, dict) else {}
        registro = {**payload, "data": {**datos, "id": datos.get("id") or data_id}}
        with self.uow_factory() as uow:
            if uow.webhooks.registrar_si_nuevo(evento_id, tipo, registro, None):
                uow.commit()
            else:
                uow.rollback()

    def _actualizar_evento_webhook(
        self, evento_id: str, data_id: str, *, procesado: bool, error: str | None = None
    ) -> None:
        """Guarda el resultado sin degradar un evento ya aplicado ni tocar el de otro pago."""
        with self.uow_factory() as uow:
            evento = uow.webhooks.obtener_para_actualizar(evento_id)
            if evento and not evento.procesado and self._es_del_pago(evento, data_id):
                evento.procesado = procesado
                evento.error = error
            uow.commit()
