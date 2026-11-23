"""Encolado de tareas RQ desde la web, SOLO para el comprobante (HU-29).

Usa un cliente Redis propio con tiempo de espera corto (~1 s): si Redis no está disponible, el encolado
falla rápido, se registra el error y NO se propaga, de modo que la confirmación del pago y la respuesta
del webhook no se retrasan ni se rompen. No cambia nada de rq-scheduler ni de las tareas periódicas.
"""
import logging

logger = logging.getLogger(__name__)
TAREA_ENVIO_COMPROBANTE = "app.modules.pagos.presentation.jobs.enviar_comprobante_pago"
TAREA_CORREO_REEMBOLSO = "app.modules.pagos.presentation.jobs.enviar_correo_reembolso"
REINTENTOS = 3
ESPERAS_REINTENTO_S = (10, 60, 300)  # espera creciente entre reintentos
TIEMPO_ESPERA_REDIS_S = 1.0


class EncoladorRq:
    def __init__(self, redis_url: str, tiempo_espera: float = TIEMPO_ESPERA_REDIS_S) -> None:
        self._redis_url = redis_url
        self._espera = tiempo_espera

    def encolar_envio_comprobante(self, pago_id: int) -> bool:
        return self._encolar(TAREA_ENVIO_COMPROBANTE, pago_id, "el comprobante")

    def encolar_correo_reembolso(self, pago_id: int) -> bool:
        return self._encolar(TAREA_CORREO_REEMBOLSO, pago_id, "el correo de reembolso")

    def _encolar(self, tarea: str, pago_id: int, que: str) -> bool:
        try:
            import redis
            from rq import Queue, Retry

            conexion = redis.from_url(
                self._redis_url, socket_connect_timeout=self._espera, socket_timeout=self._espera
            )
            Queue("default", connection=conexion).enqueue(
                tarea,
                pago_id,
                retry=Retry(max=REINTENTOS, interval=list(ESPERAS_REINTENTO_S)),
            )
            return True
        except Exception:  # noqa: BLE001 - nunca debe romper la confirmación ni el reembolso
            logger.exception("No se pudo encolar %s del pago %s (¿Redis disponible?)", que, pago_id)
            return False


class EncoladorMemoria:
    """Pruebas: recuerda las tareas encoladas; la prueba decide cuándo ejecutarlas."""

    def __init__(self) -> None:
        self.pendientes: list[int] = []
        self.reembolsos: list[int] = []

    def encolar_envio_comprobante(self, pago_id: int) -> bool:
        self.pendientes.append(pago_id)
        return True

    def encolar_correo_reembolso(self, pago_id: int) -> bool:
        self.reembolsos.append(pago_id)
        return True


class EncoladorNulo:
    """Entorno local con USE_FAKE_REDIS: no hay Redis real ni worker, así que el correo no sale."""

    def encolar_envio_comprobante(self, pago_id: int) -> bool:
        logger.info("Comprobante del pago %s no encolado: sin Redis real (USE_FAKE_REDIS).", pago_id)
        return False

    def encolar_correo_reembolso(self, pago_id: int) -> bool:
        logger.info("Correo de reembolso del pago %s no encolado: sin Redis real (USE_FAKE_REDIS).", pago_id)
        return False
