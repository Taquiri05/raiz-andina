"""Configuración productiva ficticia sin conexiones a servicios reales."""
from secrets import token_hex

from config import ProductionConfig

CLAVE_SESION = token_hex(32)
CLAVE_JWT = token_hex(32)


def valores_produccion(**cambios):
    return {
        "ENTORNO": "production",
        "SQLALCHEMY_DATABASE_URI": "mysql+pymysql://mysql.ejemplo.test:3306/base_ficticia",
        "SECRET_KEY": CLAVE_SESION,
        "JWT_SECRET_KEY": CLAVE_JWT,
        "REDIS_URL": "rediss://redis.ejemplo.test:6379/0",
        "CORS_ORIGINS": "https://app.ejemplo.test",
        "FRONTEND_URL": "https://app.ejemplo.test",
        "USE_FAKE_REDIS": False,
        "MAIL_BACKEND": "archivo",
        "MAIL_SMTP_TLS": True,
        **cambios,
    }


def configurar_produccion_de_prueba(monkeypatch):
    """La fábrica crea el motor MySQL de forma perezosa; las pruebas no abren conexiones."""
    valores = valores_produccion(SOCKETIO_MESSAGE_QUEUE=None, SENTRY_DSN=None, SWAGGER_ENABLED=False, MYSQL_SSL_CA=None)
    for clave, valor in valores.items():
        monkeypatch.setattr(ProductionConfig, clave, valor)
