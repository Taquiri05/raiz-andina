"""Configuración por entorno del backend Flask."""
import os
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()


def _segundos(variable: str, defecto: float) -> float:
    """Duración positiva en segundos; sin la variable (o vacía, o <= 0) se usa el valor por defecto."""
    valor = float(os.getenv(variable) or defecto)
    return valor if valor > 0 else defecto


class Config:
    CHATBOT_ENABLED = os.getenv("CHATBOT_ENABLED", "").strip().lower() in {"1", "true", "yes"}
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
    GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip()
    CHATBOT_TIMEOUT_S = os.getenv("CHATBOT_TIMEOUT_S", "7")
    CHATBOT_MAX_TOKENS = os.getenv("CHATBOT_MAX_TOKENS", "256")
    CHATBOT_TTL_S = os.getenv("CHATBOT_TTL_S", "900")
    CHATBOT_RPM_ORIGEN = os.getenv("CHATBOT_RPM_ORIGEN", "5")
    CHATBOT_RPM_GLOBAL = os.getenv("CHATBOT_RPM_GLOBAL", "12")
    CHATBOT_RPD_GLOBAL = os.getenv("CHATBOT_RPD_GLOBAL", "300")
    """Configuración base compartida entre entornos."""

    # Valor por defecto solo para desarrollo y pruebas (ProductionConfig lo anula y exige la variable).
    SECRET_KEY = os.getenv("SECRET_KEY", "DEFINIR_EN_ENTORNO")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", SECRET_KEY)
    # architecture.md §10: acceso de vida corta (15 min) + refresco (7 días).
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=15)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=7)
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    BCRYPT_LOG_ROUNDS = 12
    CORS_ORIGINS = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )

    # Redis: revocación de JWT (jwt:revocado:{jti}) y backend de Flask-Limiter
    # (limite:*), ver database.md §5 y architecture.md §9/§10.
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    # Solo para E2E/local sin servicio Redis: conserva BD real pero aísla
    # revocación y rate limit en fakeredis/memoria.
    USE_FAKE_REDIS = os.getenv("USE_FAKE_REDIS", "").lower() in ("1", "true", "yes")
    # ESC-07: tiempos de espera del cliente compartido (no limitan la resolución DNS) y segundos que el
    # cortocircuito rechaza sin red tras un fallo. No afectan a Socket.IO, RQ ni Flask-Limiter.
    REDIS_SOCKET_TIMEOUT_S = _segundos("REDIS_SOCKET_TIMEOUT_S", 0.5)
    REDIS_SOCKET_CONNECT_TIMEOUT_S = _segundos("REDIS_SOCKET_CONNECT_TIMEOUT_S", 0.5)
    REDIS_CORTOCIRCUITO_VENTANA_S = _segundos("REDIS_CORTOCIRCUITO_VENTANA_S", 5.0)
    # Socket.IO usa Redis solo cuando REDIS_URL se configuró explícitamente.
    # Así el desarrollo mínimo y pytest pueden funcionar sin cola, mientras
    # que las réplicas productivas comparten broadcasts por este mismo Redis.
    # Se puede fijar explícitamente vacío para un proceso local/E2E sin
    # Redis; si no se declara, comparte REDIS_URL entre las réplicas.
    SOCKETIO_MESSAGE_QUEUE = os.getenv("SOCKETIO_MESSAGE_QUEUE", os.getenv("REDIS_URL"))
    SOCKETIO_REDIS_CHANNEL = os.getenv("SOCKETIO_REDIS_CHANNEL", "raiz_andina_socketio")
    RATELIMIT_STORAGE_URI = "memory://" if USE_FAKE_REDIS else REDIS_URL
    RATELIMIT_HEADERS_ENABLED = True
    # ESC-07/10: si Redis falla, Flask-Limiter conserva los límites de cada
    # ruta en memoria del proceso. Es fail-open entre réplicas, pero no deja
    # al login sin el umbral local de 5 intentos/min ni entrega un 500.
    RATELIMIT_IN_MEMORY_FALLBACK_ENABLED = True
    # CIDR/IP del proxy que puede enviar CF-Connecting-IP. Vacío por defecto:
    # el origen no confía en una cabecera que un cliente pueda falsificar.
    TRUSTED_PROXY_CIDRS = tuple(
        valor.strip()
        for valor in os.getenv("TRUSTED_PROXY_CIDRS", "").split(",")
        if valor.strip()
    )
    # Prefijo de clave en Redis: limite:* (database.md §5)
    RATELIMIT_KEY_PREFIX = "limite"
    # ESC-10: 5 intentos de login por minuto por IP (ajustable, ver quality-scenarios.md).
    RATELIMIT_LOGIN = os.getenv("RATELIMIT_LOGIN", "5 per minute")
    # Recuperar contraseña (RF-AUT-07): evita enumerar correos y spam de envíos.
    RATELIMIT_RECUPERAR = os.getenv("RATELIMIT_RECUPERAR", "3 per minute")
    # Consulta y cancelación de reservas por código/token (acceso público): frena la adivinación.
    RATELIMIT_RESERVA_ACCESO = os.getenv("RATELIMIT_RESERVA_ACCESO", "20 per minute")
    # Lista de espera (HU-38): inscribirse y consultar o salir por id; mismo patrón que reservas.
    RATELIMIT_LISTA_ESPERA = os.getenv("RATELIMIT_LISTA_ESPERA", "20 per minute")

    # Recuperación de contraseña (RF-AUT-07, HU-06).
    FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")
    TOKEN_RECUPERACION_MINUTOS = 30  # HU-06 CA1
    # Piso de tiempo de respuesta de POST /auth/recuperar: hace que el correo
    # registrado (crea token + "envía") y el no registrado (no hace nada) sean
    # indistinguibles por latencia (HU-06 CA3).
    RECUPERAR_TIEMPO_MINIMO_S = 0.3

    # Cloudinary: fotos de producto (RF-MEN-04).
    CLOUDINARY_CLOUD_NAME = os.getenv("CLOUDINARY_CLOUD_NAME")
    CLOUDINARY_API_KEY = os.getenv("CLOUDINARY_API_KEY")
    CLOUDINARY_API_SECRET = os.getenv("CLOUDINARY_API_SECRET")
    # Borrado en Cloudinary al reemplazar o quitar una imagen. Apagado por defecto: varias bases pueden compartir
    # los mismos recursos y el borrado no se puede deshacer. Las subidas no dependen de esta opción.
    CLOUDINARY_ELIMINACION_REMOTA = os.getenv("CLOUDINARY_ELIMINACION_REMOTA", "0").lower() in ("1", "true", "yes")

    # Mercado Pago: pagos (RF-PAG-01 a 03). Opcionales a propósito — todavía
    # no hay cuenta/llaves reales de Mercado Pago. La app debe arrancar
    # igual sin ellas; solo fallan con un error claro al intentar llamar a
    # la API de verdad (ver app/integrations/mercadopago.py), nunca al
    # levantar el servidor.
    MP_PUBLIC_KEY = os.getenv("MP_PUBLIC_KEY")
    MP_ACCESS_TOKEN = os.getenv("MP_ACCESS_TOKEN")
    MP_WEBHOOK_SECRET = os.getenv("MP_WEBHOOK_SECRET")
    # La clase debe implementar app.integrations.pasarela_pago.PasarelaPago.
    # Cambiar de proveedor solo requiere desplegar otro adaptador dentro de
    # integrations/ y ajustar esta variable de entorno.
    PAGO_GATEWAY_CLASS = os.getenv(
        "PAGO_GATEWAY_CLASS",
        "app.integrations.mercadopago.MercadoPagoPasarela",
    )
    # ESC-08: la conciliación inicia tras 5 min y evita consultar sin límite
    # los pagos que Mercado Pago aún no encuentra.
    PAGOS_CONCILIACION_MAX_INTENTOS = int(
        os.getenv("PAGOS_CONCILIACION_MAX_INTENTOS", "5")
    )

    # Reembolsos (HU-30): "conexión,lectura" en segundos. Un Mercado Pago lento no debe dejar bloqueada la
    # petición ni la fila del pago más allá de este tiempo. El cobro conserva su propio timeout.
    MP_REEMBOLSO_TIMEOUT_S = os.getenv("MP_REEMBOLSO_TIMEOUT_S", "3,10")
    # V18: reintento de reembolso de un pago tardío. Tope de intentos (al agotarlo el pago queda «por devolver» con una
    # sola alerta), máximo de pagos por ciclo del job y holgura mínima desde la confirmación (segundos).
    REEMBOLSO_REINTENTOS_MAX = int(os.getenv("REEMBOLSO_REINTENTOS_MAX", "5"))
    REEMBOLSO_JOB_LIMITE = int(os.getenv("REEMBOLSO_JOB_LIMITE", "20"))
    REEMBOLSO_JOB_HOLGURA_S = int(os.getenv("REEMBOLSO_JOB_HOLGURA_S", "60"))
    # Nombre del entorno (development | testing | production): lo usa el selector de pasarela de reembolso.
    ENTORNO = "development"

    # Correo del comprobante de pago (HU-29). MAIL_BACKEND: archivo | smtp | memoria.
    # "archivo" (desarrollo) escribe un .eml por mensaje; "smtp" usa MAIL_SMTP_* (Mailpit local o el
    # SMTP real de la Fase 4); "memoria" es solo para pytest. No afecta al correo de recuperación (HU-05).
    MAIL_BACKEND = os.getenv("MAIL_BACKEND", "archivo")
    MAIL_ARCHIVO_DIR = os.getenv("MAIL_ARCHIVO_DIR", "var/correos")
    MAIL_ARCHIVO_MAX = int(os.getenv("MAIL_ARCHIVO_MAX", "200"))
    MAIL_FROM = os.getenv("MAIL_FROM", "Raíz Andina <no-responder@raizandina.pe>")
    MAIL_SMTP_HOST = os.getenv("MAIL_SMTP_HOST", "localhost")
    MAIL_SMTP_PORT = int(os.getenv("MAIL_SMTP_PORT", "587"))
    MAIL_SMTP_USER = os.getenv("MAIL_SMTP_USER")
    MAIL_SMTP_PASSWORD = os.getenv("MAIL_SMTP_PASSWORD")
    MAIL_SMTP_TLS = os.getenv("MAIL_SMTP_TLS", "1").lower() in ("1", "true", "yes")

    # Documentación OpenAPI/Swagger (/apidocs, /apispec.json): activa por defecto; SWAGGER_ENABLED=0 la desactiva.
    SWAGGER_ENABLED = os.getenv("SWAGGER_ENABLED", "1").lower() in ("1", "true", "yes")

    # Sentry (opcional): solo se activa si SENTRY_DSN tiene valor Y el paquete sentry-sdk está instalado.
    # Sin DSN no se importa ni se inicializa nada. Sin datos personales por defecto.
    SENTRY_DSN = os.getenv("SENTRY_DSN")
    SENTRY_TRACES_SAMPLE_RATE = float(os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0") or 0)


class DevelopmentConfig(Config):
    """Entorno de desarrollo local."""

    DEBUG = True
    # Sin valor por defecto: la cadena de conexión (con su contraseña) vive solo en backend/.env o en el entorno.
    # Si falta, create_app se niega a arrancar con un mensaje claro (app/core/infrastructure/config_obligatoria.py).
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL_DEV")


class TestingConfig(Config):
    """Entorno de pruebas con SQLite en memoria y Redis en memoria (fakeredis)."""

    TESTING = True
    ENTORNO = "testing"
    SECRET_KEY = "testing-only-session-key-not-for-production"
    JWT_SECRET_KEY = "testing-only-jwt-signing-key-not-for-production"
    # Fijo: la documentación siempre está disponible en pytest, aunque el .env local la desactive.
    SWAGGER_ENABLED = True
    MP_REEMBOLSO_TIMEOUT_S = "1,2"
    REEMBOLSO_REINTENTOS_MAX = 3
    REEMBOLSO_JOB_HOLGURA_S = 0
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    BCRYPT_LOG_ROUNDS = 4  # Más rápido en tests
    # La revocación de JWT usa fakeredis (ver app/extensions.py); Flask-Limiter
    # usa su backend en memoria — ambos aislados por prueba, no requieren un
    # servidor Redis real.
    RATELIMIT_STORAGE_URI = "memory://"
    USE_FAKE_REDIS = True
    SOCKETIO_MESSAGE_QUEUE = None
    RATELIMIT_ENABLED = True
    # Fijo (no heredado de `Config`/`.env`): test_rate_limiting.py (ESC-10)
    # verifica el valor exacto de 5/minuto. Un RATELIMIT_LOGIN subido en el
    # .env local para correr la suite E2E de Playwright contra el backend de
    # desarrollo no debe filtrarse a "testing" y romper esa aserción.
    RATELIMIT_LOGIN = "5 per minute"
    RATELIMIT_RECUPERAR = "3 per minute"
    RATELIMIT_RESERVA_ACCESO = "10 per minute"
    RATELIMIT_LISTA_ESPERA = "10 per minute"
    RECUPERAR_TIEMPO_MINIMO_S = 0
    # Fijo: ningún correo sale a disco ni a la red en pytest.
    MAIL_BACKEND = "memoria"
    CLOUDINARY_ELIMINACION_REMOTA = False


class ProductionConfig(Config):
    """Entorno de producción con servicios y orígenes explícitos."""

    DEBUG = False
    ENTORNO = "production"
    # En producción la documentación es opt-in: solo se publica con SWAGGER_ENABLED=1 explícito.
    SWAGGER_ENABLED = os.getenv("SWAGGER_ENABLED", "0").lower() in ("1", "true", "yes")
    # En producción el correo sale por SMTP salvo que se indique otra cosa.
    MAIL_BACKEND = os.getenv("MAIL_BACKEND", "smtp")
    # Sin «localhost» por defecto: con SMTP en producción MAIL_SMTP_HOST es obligatorio (la app no arranca sin él).
    MAIL_SMTP_HOST = os.getenv("MAIL_SMTP_HOST")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")
    REDIS_URL = os.getenv("REDIS_URL")
    RATELIMIT_STORAGE_URI = REDIS_URL
    RATELIMIT_ENABLED = True
    MYSQL_SSL_CA = os.getenv("MYSQL_SSL_CA")
    SQLALCHEMY_ENGINE_OPTIONS = {"hide_parameters": True}
    CORS_ORIGINS = os.getenv("CORS_ORIGINS")
    FRONTEND_URL = os.getenv("FRONTEND_URL")
    # Sin valores por defecto: en producción la firma de tokens nunca puede usar una clave conocida.
    # create_app valida las variables obligatorias antes de iniciar las extensiones.
    SECRET_KEY = os.getenv("SECRET_KEY")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")


config = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
