"""L1 (ESC-10): 100 intentos de login por minuto desde una sola IP, con el límite por defecto (5 por minuto).

Corrida aparte de las demás. Usa una cuenta inexistente: no necesita ni prueba credenciales reales. Lo esperado es
que solo unos pocos intentos lleguen a validarse (401) y el resto reciba 429. En el informe las peticiones aparecen
como `auth/login [401]` y `auth/login [429]`; cualquier otro estado cuenta como fallo.

    locust -f loadtests/locustfile_login.py --host http://127.0.0.1:5000 --headless -u 1 -r 1 -t 2m

Limitación: desde una sola IP no se puede comprobar «usuarios legítimos de otras IP no afectados».
"""
from __future__ import annotations

from locust import FastHttpUser, constant_throughput, task

from barrera import exigir_base

INTENTOS_POR_MIN = 100


class AtacanteLogin(FastHttpUser):
    fixed_count = 1
    wait_time = constant_throughput(INTENTOS_POR_MIN / 60.0)
    network_timeout = 30.0
    connection_timeout = 30.0

    def on_start(self):
        exigir_base(self.environment, self.host)

    @task
    def intentar(self):
        with self.client.post(
            "/api/auth/login",
            json={"email": "nadie@ejemplo.test", "password": "clave-inexistente-de-carga"},
            name="auth/login",
            catch_response=True,
        ) as respuesta:
            respuesta.request_meta["name"] = f"auth/login [{respuesta.status_code}]"
            if respuesta.status_code in (401, 429):
                respuesta.success()
            else:
                respuesta.failure(f"estado {respuesta.status_code}")
