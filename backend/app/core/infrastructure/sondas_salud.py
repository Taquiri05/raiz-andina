"""Consultas de disponibilidad de bajo costo para la sonda de readiness."""

from redis.exceptions import RedisError
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool

from app.core.infrastructure.transporte_tls import exigir_tls_mysql
from app.extensions import crear_cliente_redis


def configurar_sondas(app, motor, contexto_mysql):
    if motor.dialect.name == "mysql":
        # La sonda no usa el pool de las peticiones. Limita la espera en el driver.
        motor = create_engine(
            motor.url, poolclass=NullPool, hide_parameters=True,
            connect_args={"connect_timeout": 1, "read_timeout": 1, "write_timeout": 1},
        )
        if contexto_mysql is not None:
            exigir_tls_mysql(motor, contexto_mysql)
    app.extensions["sonda_sql"] = motor

    redis = app.extensions["redis"]
    if not (app.testing or app.config.get("USE_FAKE_REDIS")):
        redis = crear_cliente_redis(
            app.config["REDIS_URL"], timeout_s=0.5, connect_timeout_s=0.5, ventana_s=1,
        )
    app.extensions["sonda_redis"] = redis


def comprobar_dependencias(app):
    estados = {"mysql": "ok", "redis": "ok"}
    try:
        with app.extensions["sonda_sql"].connect() as conexion:
            conexion.execute(text("SELECT 1"))
    except (SQLAlchemyError, OSError) as error:
        estados["mysql"] = "unavailable"
        app.logger.warning("Sonda SQL no disponible (%s).", type(error).__name__)

    try:
        if not app.extensions["sonda_redis"].ping():
            estados["redis"] = "unavailable"
    except (RedisError, OSError) as error:
        estados["redis"] = "unavailable"
        app.logger.warning("Sonda Redis no disponible (%s).", type(error).__name__)
    return estados
