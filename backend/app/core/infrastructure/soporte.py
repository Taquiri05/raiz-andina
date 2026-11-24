"""Implementación de soporte de desarrollo sobre los adaptadores reales."""
from datetime import datetime, timedelta
from uuid import uuid4

from app.core.domain.soporte import ErrorSoporteDesarrollo
from app.core.events import publish
from app.extensions import db
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.modules.pagos.bootstrap import crear_confirmador_pago
from app.modules.autenticacion.infrastructure.mailer import CorreoDesarrolloRedis
from app.modules.pedidos.infrastructure.operaciones import _datos_evento_pedido
from app.core.domain.tiempo import ahora_columna


class OperacionesSoporteDesarrolloSqlAlchemy:
    def confirmar_pago(self, pedido_id: int) -> dict:
        pedido = db.session.get(Pedido, pedido_id)
        if pedido is None:
            raise ErrorSoporteDesarrollo("Pedido no encontrado.", 404)
        # HU-29: si el pedido aún no tiene ningún pago, se crea un Pago ONLINE de prueba y se confirma con
        # el MISMO caso de uso de la confirmación real (número de comprobante, pagado_at y evento tras el
        # commit). El identificador externo es claramente ficticio ("dev-...") y único.
        if pedido.modalidad != "EN_MESA" and db.session.query(Pago.id).filter_by(pedido_id=pedido.id).first() is None:
            identificador = f"dev-{uuid4().hex[:24]}"
            db.session.add(
                Pago(pedido_id=pedido.id, metodo="TARJETA", canal="ONLINE", monto=pedido.total,
                     estado="PENDIENTE", mp_payment_id=identificador)
            )
            db.session.commit()
            crear_confirmador_pago().ejecutar(identificador, {"exitoso": True})
            db.session.refresh(pedido)
            return pedido.to_dict()
        if pedido.estado_pago != "CONFIRMADO":
            pedido.estado_pago = "CONFIRMADO"
            pedido.pagado_at = ahora_columna()
            db.session.commit()
            publish("pago_confirmado", _datos_evento_pedido(pedido))
        return pedido.to_dict()

    def obtener_ultimo_correo(self, destinatario: str):
        return CorreoDesarrolloRedis().obtener_ultimo(destinatario)

    def envejecer_pedido(self, pedido_id: int, minutos: int) -> dict:
        """Retrocede las marcas de espera para probar la alerta sin esperar."""
        pedido = db.session.get(Pedido, pedido_id)
        if pedido is None:
            raise ErrorSoporteDesarrollo("Pedido no encontrado.", 404)
        atraso = timedelta(minutes=minutos)
        pedido.estado_cambiado_at = pedido.estado_cambiado_at - atraso
        if pedido.pagado_at is not None:
            pedido.pagado_at = pedido.pagado_at - atraso
        db.session.commit()
        return pedido.to_dict(include_detalles=False)

    def ejecutar_alerta_demora(self) -> int:
        from app.modules.pedidos.bootstrap import crear_alertador_pedidos_demorados

        return crear_alertador_pedidos_demorados().ejecutar()
