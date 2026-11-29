"""Contextos TLS y conexión MySQL sin alternativa en texto claro."""
import ssl

from pymysql.connections import Connection
from pymysql.constants import CLIENT, CR
from pymysql.err import OperationalError
from sqlalchemy import event


def contexto_tls(archivo_ca: str | None = None) -> ssl.SSLContext:
    contexto = ssl.create_default_context(cafile=archivo_ca)
    contexto.minimum_version = ssl.TLSVersion.TLSv1_2
    return contexto


class ConexionMySQLTLS(Connection):
    def _request_authentication(self):
        # PyMySQL puede continuar sin TLS si el servidor no anuncia CLIENT.SSL.
        # Comprobar la capacidad antes de que el driver envíe la autenticación.
        if not self.ssl or not self.server_capabilities & CLIENT.SSL:
            raise OperationalError(CR.CR_SSL_CONNECTION_ERROR, "El servidor MySQL no ofrece TLS.")
        return super()._request_authentication()


def exigir_tls_mysql(motor, contexto: ssl.SSLContext) -> None:
    @event.listens_for(motor, "do_connect")
    def conectar(_dialecto, _registro, argumentos, opciones):
        return ConexionMySQLTLS(*argumentos, **{**opciones, "ssl": contexto})
