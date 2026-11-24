"""Soporte de desarrollo con falso, sin Flask ni base de datos."""
from app.core.application.soporte import ServicioSoporteDesarrollo


class OperacionesFalsas:
    def confirmar_pago(self, pedido_id): return {"id": pedido_id, "estado_pago": "CONFIRMADO"}
    def obtener_ultimo_correo(self, destinatario): return {"destinatario": destinatario}


def test_soporte_delega_confirmacion_y_buzon_por_puerto():
    servicio = ServicioSoporteDesarrollo(OperacionesFalsas())
    assert servicio.confirmar_pago(9)["id"] == 9
    assert servicio.obtener_ultimo_correo("a@raiz.pe")["destinatario"] == "a@raiz.pe"
