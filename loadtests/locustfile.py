"""Pruebas de carga (Locust) de Raíz Andina: carta, pedido y tablero de cocina (KDS).

SOLO contra una instancia aislada que use la base `raiz_andina_e2e` (ver loadtests/README.md). Antes de generar
tráfico consulta `GET /api/health` y exige `database == "raiz_andina_e2e"`; si falta o no coincide, la prueba se
detiene sin enviar una sola petición más. Nunca apuntar a `raiz_andina_dev`, a `raiz_andina_verif` ni a producción.

No se ejecuta desde pytest ni guarda credenciales: usuario y clave de cocina, sede y producto llegan por variables
de entorno. Escenarios (pesos entre paréntesis):

  * ClienteCarta (10): carta pública (categorías y platillos de la sede) y consulta de un pedido propio.
  * ClientePedido (2): crea un pedido de recojo como invitado y consulta su estado con el token de seguimiento.
  * CocinaKds (1): tablero de cocina de la sede (solo lectura; no avanza ningún pedido).
"""
from __future__ import annotations

import logging
import os
import random

from locust import HttpUser, between, events, task

registro = logging.getLogger("loadtests")
BASE_PERMITIDA = "raiz_andina_e2e"
SEDE_ID = int(os.getenv("LOADTEST_SEDE_ID", "1"))
PRODUCTO_ID = os.getenv("LOADTEST_PRODUCTO_ID")  # producto activo de esa sede; sin él no se crean pedidos
KDS_EMAIL = os.getenv("LOADTEST_KDS_EMAIL")
KDS_PASSWORD = os.getenv("LOADTEST_KDS_PASSWORD")

_token_kds: str | None = None


def _abortar(entorno, motivo: str) -> None:
    """Detiene la prueba antes de generar carga y deja el motivo en la consola de Locust."""
    registro.error("ABORTADO: %s", motivo)
    entorno.process_exit_code = 2
    if entorno.runner is not None:
        entorno.runner.quit()


@events.test_start.add_listener
def verificar_base_aislada(environment, **_kwargs):
    """Barrera: solo `raiz_andina_e2e`. Se ejecuta una vez por corrida, antes de los usuarios virtuales."""
    global _token_kds
    import requests

    host = (environment.host or "").rstrip("/")
    if not host:
        return _abortar(environment, "falta --host (por ejemplo http://127.0.0.1:5000).")
    try:
        respuesta = requests.get(f"{host}/api/health", timeout=10)
        base = respuesta.json().get("database") if respuesta.ok else None
    except (requests.RequestException, ValueError):
        base = None
    if base != BASE_PERMITIDA:
        return _abortar(
            environment,
            f"GET /api/health no informa database={BASE_PERMITIDA!r}. Levanta la API E2E con DB_NAME_OVERRIDE y reintenta.",
        )
    if KDS_EMAIL and KDS_PASSWORD:
        # Un solo login para todos los usuarios de cocina: el límite de login (5/min por IP) no permite uno por usuario.
        login = requests.post(f"{host}/api/auth/login", json={"email": KDS_EMAIL, "password": KDS_PASSWORD}, timeout=10)
        _token_kds = login.json().get("access_token") if login.ok else None
        if _token_kds is None:
            registro.warning("El login de cocina falló; el escenario KDS no enviará peticiones.")


class ClienteCarta(HttpUser):
    """Navega la carta pública como lo hace un cliente al elegir qué pedir."""

    wait_time = between(1, 3)
    weight = 10

    def on_start(self):
        respuesta = self.client.get(f"/api/categorias?sede_id={SEDE_ID}", name="carta/categorias")
        self.categorias = [c["id"] for c in respuesta.json()] if respuesta.ok and isinstance(respuesta.json(), list) else []

    @task(5)
    def ver_carta_completa(self):
        self.client.get(f"/api/platillos?sede_id={SEDE_ID}", name="carta/platillos")

    @task(3)
    def ver_una_categoria(self):
        if self.categorias:
            self.client.get(
                f"/api/platillos?sede_id={SEDE_ID}&categoria_id={random.choice(self.categorias)}",
                name="carta/platillos?categoria",
            )

    @task(2)
    def ver_categorias(self):
        self.client.get(f"/api/categorias?sede_id={SEDE_ID}", name="carta/categorias")


class ClientePedido(HttpUser):
    """Invitado que crea un pedido de recojo y consulta su estado (sin login: no choca con el límite de login)."""

    wait_time = between(2, 5)
    weight = 2

    def on_start(self):
        self.codigo = self.token = None

    @task(1)
    def crear_pedido(self):
        if not PRODUCTO_ID:
            return  # sin LOADTEST_PRODUCTO_ID el escenario no escribe nada
        numero = random.randint(100000, 999999)
        with self.client.post(
            "/api/pedidos",
            name="pedidos/crear",
            catch_response=True,
            json={
                "sede_id": SEDE_ID,
                "modalidad": "RECOJO",
                "items": [{"producto_id": int(PRODUCTO_ID), "cantidad": 1}],
                "invitado_nombre": "Carga Prueba",
                "invitado_telefono": f"9{numero:08d}"[:9],
                "invitado_email": f"carga{numero}@ejemplo.test",
            },
        ) as respuesta:
            if respuesta.status_code == 201:
                cuerpo = respuesta.json()
                self.codigo, self.token = cuerpo.get("codigo"), cuerpo.get("token_seguimiento")
                respuesta.success()
            else:
                respuesta.failure(f"estado {respuesta.status_code}")

    @task(3)
    def consultar_estado(self):
        if self.codigo and self.token:
            self.client.get(
                f"/api/pedidos/estado/{self.codigo}", headers={"X-Seguimiento-Token": self.token}, name="pedidos/estado"
            )


class CocinaKds(HttpUser):
    """Tablero de cocina de la sede: carga de lectura; no cambia el estado de ningún pedido."""

    wait_time = between(1, 2)
    weight = 1

    @task
    def consultar_tablero(self):
        if _token_kds:
            self.client.get("/api/cocina/pedidos", headers={"Authorization": f"Bearer {_token_kds}"}, name="cocina/pedidos")
