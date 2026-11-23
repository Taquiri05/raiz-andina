"""Fachada temporal del contrato de Pagos.

La implementación vive en ``app.modules.pagos``. Esta ruta se conserva para
los imports y rutas configuradas de instalaciones existentes durante la
migración módulo por módulo.
"""
from app.modules.pagos.application.ports import (
    PagoGateway as PasarelaPago,
    PagoGatewayError as PasarelaPagoError,
    PagoGatewayNoConfigurada as PasarelaPagoNoConfigurada,
)
from app.modules.pagos.infrastructure.gateway import (
    configurar_pasarela_pago,
    crear_pasarela_configurada,
    obtener_pasarela_pago,
)

__all__ = (
    "PasarelaPago",
    "PasarelaPagoError",
    "PasarelaPagoNoConfigurada",
    "configurar_pasarela_pago",
    "crear_pasarela_configurada",
    "obtener_pasarela_pago",
)
