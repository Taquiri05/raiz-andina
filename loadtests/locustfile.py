"""Pruebas de carga (Locust) de Raíz Andina: carta pública, pedidos, seguimiento y tablero de cocina (KDS).

SOLO contra la instancia de carga que usa la base `raiz_andina_e2e` (ver loadtests/README.md y barrera.py).
Nunca apuntar a `raiz_andina_dev`, a `raiz_andina_verif` ni a producción. No guarda credenciales.

Usuarios virtuales:
  * ClientePedido: cantidad FIJA (10 por defecto, incluidos en `-u`) que entre todos crean 50 pedidos/min, sin
    importar cuántos usuarios haya (ESC-02).
  * Visitante: el resto. Por cada 50: ~45 miran la carta, ~4 siguen un pedido y ~1 mira la cocina (tope total 20).

Variables de entorno (todas opcionales salvo las de cocina):
  LOADTEST_SEDE_IDS="1,2,3"        sedes entre las que se reparte la carga
  LOADTEST_KDS_EMAILS              cuentas de cocina separadas por coma; cada proceso usa UNA (un login por proceso)
  LOADTEST_KDS_PASSWORD            clave de esas cuentas
  LOADTEST_SIN_COCINA=1            corre sin el tablero de cocina
  LOADTEST_PROCESOS=1              número de procesos worker (reparte el tope de cocina)
  LOADTEST_KDS_TOPE=20             tope total de usuarios de cocina
  LOADTEST_PEDIDOS_POR_MIN=50      tasa total de creación de pedidos
  LOADTEST_PEDIDOS_USUARIOS=10     usuarios que se reparten esa tasa
  LOADTEST_ESPERA_CARTA="2,6"      espera entre visitas a la carta, en segundos (cada visita son 2 peticiones)
  LOADTEST_CORRIDA                 etiqueta de la corrida (letras, números y guiones) para verificar filas
  LOADTEST_SALIDA                  carpeta donde guardar los códigos de los pedidos confirmados con 201
"""
from __future__ import annotations

import itertools
import logging
import os
import random
import re
import time
from collections import deque
from pathlib import Path

import gevent
from gevent.lock import Semaphore
from locust import FastHttpUser, constant_throughput, events, task
from locust.exception import StopUser

from barrera import exigir_base, rechazar

registro = logging.getLogger("loadtests")

PRODUCTO_CARGA = "Producto de carga"  # lo crea sembrar_datos_carga.py, uno por sede
SEDE_IDS = [int(v) for v in os.getenv("LOADTEST_SEDE_IDS", "1,2,3").split(",") if v.strip()]
KDS_EMAILS = [v.strip() for v in os.getenv("LOADTEST_KDS_EMAILS", "").split(",") if v.strip()]
KDS_PASSWORD = os.getenv("LOADTEST_KDS_PASSWORD")
SIN_COCINA = os.getenv("LOADTEST_SIN_COCINA") == "1"
PROCESOS = max(int(os.getenv("LOADTEST_PROCESOS", "1")), 1)
KDS_TOPE_POR_PROCESO = int(os.getenv("LOADTEST_KDS_TOPE", "20")) // PROCESOS
PEDIDOS_POR_MIN = float(os.getenv("LOADTEST_PEDIDOS_POR_MIN", "50"))
PEDIDOS_USUARIOS = int(os.getenv("LOADTEST_PEDIDOS_USUARIOS", "10"))
INTERVALO_PEDIDO_S = 60.0 * PEDIDOS_USUARIOS / PEDIDOS_POR_MIN
ESPERA_CARTA = tuple(float(v) for v in os.getenv("LOADTEST_ESPERA_CARTA", "2,6").split(","))
ESPERA_SEGUIMIENTO = (2.0, 5.0)
ESPERA_COCINA = (1.0, 2.0)
CORRIDA = re.sub(r"[^A-Za-z0-9-]", "", os.getenv("LOADTEST_CORRIDA", ""))[:40]
NOMBRE_INVITADO = f"Carga {CORRIDA}".strip() if CORRIDA else "Carga Prueba"
SALIDA = os.getenv("LOADTEST_SALIDA")

# El access token dura 15 min (config.py): se renueva con margen.
RENOVAR_TOKEN_S = 12 * 60
REINTENTO_LOGIN_S = 15

# Reparto de cada bloque de 50 visitantes: 1 de cocina (2 %), 4 de seguimiento (8 %) y 45 de carta (90 %).
POSICIONES_COCINA = frozenset({2})
POSICIONES_SEGUIMIENTO = frozenset({4, 16, 29, 41})

_pedidos_creados: deque[tuple[str, str]] = deque(maxlen=500)
_productos: dict[int, int] = {}
_candado_productos = Semaphore()


class _Estado:
    """Contadores por proceso; se reinician en cada corrida."""

    def __init__(self) -> None:
        self.visitantes = itertools.count()
        self.cocina = 0


_estado = _Estado()


class _SesionCocina:
    """Una sola sesión de cocina por proceso, renovada antes de que venza el access token."""

    def __init__(self) -> None:
        self.candado = Semaphore()
        self.reiniciar()

    def reiniciar(self) -> None:
        self.access = self.refresh = None
        self.emitido = self.ultimo_intento = 0.0

    def token(self, usuario) -> str | None:
        with self.candado:
            ahora = time.monotonic()
            if self.access and ahora - self.emitido < RENOVAR_TOKEN_S:
                return self.access
            if ahora - self.ultimo_intento < REINTENTO_LOGIN_S:
                return self.access
            self.ultimo_intento = ahora
            if self.refresh and self._renovar(usuario):
                return self.access
            self._iniciar(usuario)
            return self.access

    def invalidar(self) -> None:
        with self.candado:
            self.emitido = 0.0

    def _renovar(self, usuario) -> bool:
        with usuario.client.post(
            "/api/auth/refresh",
            headers={"Authorization": f"Bearer {self.refresh}"},
            name="auth/refresh-kds",
            catch_response=True,
        ) as respuesta:
            if respuesta.status_code != 200:
                respuesta.failure(f"estado {respuesta.status_code}")
                self.refresh = None
                return False
            self.access, self.emitido = respuesta.json()["access_token"], time.monotonic()
            respuesta.success()
            return True

    def _iniciar(self, usuario) -> None:
        indice = getattr(usuario.environment.runner, "worker_index", 0) or 0
        email = KDS_EMAILS[max(indice, 0) % len(KDS_EMAILS)]
        with usuario.client.post(
            "/api/auth/login",
            json={"email": email, "password": KDS_PASSWORD},
            name="auth/login-kds",
            catch_response=True,
        ) as respuesta:
            if respuesta.status_code != 200:
                respuesta.failure(f"estado {respuesta.status_code}")
                return
            cuerpo = respuesta.json()
            self.access, self.refresh = cuerpo["access_token"], cuerpo.get("refresh_token")
            self.emitido = time.monotonic()
            respuesta.success()


_cocina = _SesionCocina()


@events.test_start.add_listener
def _preparar_corrida(environment, **_kwargs):
    _estado.visitantes = itertools.count()
    _estado.cocina = 0
    _cocina.reiniciar()
    _pedidos_creados.clear()
    _productos.clear()
    if not SIN_COCINA and not (KDS_EMAILS and KDS_PASSWORD):
        rechazar(
            environment,
            "faltan LOADTEST_KDS_EMAILS y LOADTEST_KDS_PASSWORD (o define LOADTEST_SIN_COCINA=1 a propósito).",
        )


class ClientePedido(FastHttpUser):
    """Invitado que crea pedidos de recojo a un ritmo fijo, repartidos entre las sedes."""

    fixed_count = PEDIDOS_USUARIOS
    wait_time = constant_throughput(1.0 / INTERVALO_PEDIDO_S)
    network_timeout = 30.0
    connection_timeout = 30.0

    def on_start(self):
        exigir_base(self.environment, self.host)
        self.turno = random.randrange(len(SEDE_IDS))
        gevent.sleep(random.uniform(0, INTERVALO_PEDIDO_S))  # evita la ráfaga inicial de todos a la vez

    def _producto(self, sede_id: int) -> int | None:
        """Id del producto de carga de la sede; 0 si la carta no lo tiene; None si la consulta falló (se reintenta)."""
        with _candado_productos:
            if sede_id not in _productos:
                with self.client.get(
                    f"/api/categorias?sede_id={sede_id}", name="preparacion/producto", catch_response=True
                ) as respuesta:
                    if respuesta.status_code != 200:
                        respuesta.failure(f"estado {respuesta.status_code}")
                        return None
                    _productos[sede_id] = next(
                        (
                            platillo["id"]
                            for categoria in respuesta.json()
                            for platillo in categoria.get("platillos", [])
                            if platillo["nombre"] == PRODUCTO_CARGA and platillo.get("disponible")
                        ),
                        0,
                    )
                    respuesta.success()
            return _productos[sede_id]

    @task
    def crear_pedido(self):
        sede_id = SEDE_IDS[self.turno % len(SEDE_IDS)]
        self.turno += 1
        producto_id = self._producto(sede_id)
        if producto_id is None:
            return  # fallo pasajero ya contado en las estadísticas
        if not producto_id:
            rechazar(self.environment, f"la sede {sede_id} no tiene «{PRODUCTO_CARGA}»: falta sembrar los datos.")
            raise StopUser()
        numero = random.randrange(10**8)
        with self.client.post(
            "/api/pedidos",
            name="pedidos/crear",
            catch_response=True,
            json={
                "sede_id": sede_id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": producto_id, "cantidad": 1}],
                "invitado_nombre": NOMBRE_INVITADO,
                "invitado_telefono": f"9{numero:08d}",
                "invitado_email": f"carga{numero}@ejemplo.test",
            },
        ) as respuesta:
            if respuesta.status_code != 201:
                respuesta.failure(f"estado {respuesta.status_code}")
                return
            cuerpo = respuesta.json()
            respuesta.success()
        _pedidos_creados.append((cuerpo["codigo"], cuerpo["token_seguimiento"]))
        _anotar_codigo(cuerpo["codigo"])


def _anotar_codigo(codigo: str) -> None:
    """Un código por línea (sin tokens ni datos personales): sirve para comprobar «0 pedidos perdidos»."""
    if not SALIDA:
        return
    carpeta = Path(SALIDA)
    carpeta.mkdir(parents=True, exist_ok=True)
    with open(carpeta / f"codigos_{CORRIDA or 'corrida'}_{os.getpid()}.txt", "a", encoding="utf-8") as archivo:
        archivo.write(f"{codigo}\n")


class Visitante(FastHttpUser):
    """Un usuario conectado: carta (≈90 %), seguimiento de pedido (≈8 %) o tablero de cocina (≈2 %, con tope)."""

    network_timeout = 30.0
    connection_timeout = 30.0

    def on_start(self):
        exigir_base(self.environment, self.host)
        posicion = next(_estado.visitantes) % 50
        self.papel = "carta"
        if posicion in POSICIONES_COCINA and not SIN_COCINA and _estado.cocina < KDS_TOPE_POR_PROCESO:
            _estado.cocina += 1
            self.papel = "cocina"
        elif posicion in POSICIONES_SEGUIMIENTO:
            self.papel = "seguimiento"

    def on_stop(self):
        if getattr(self, "papel", None) == "cocina":
            _estado.cocina -= 1

    def wait_time(self):
        rango = {"carta": ESPERA_CARTA, "seguimiento": ESPERA_SEGUIMIENTO, "cocina": ESPERA_COCINA}
        return random.uniform(*rango[getattr(self, "papel", "carta")])

    @task
    def actuar(self):
        getattr(self, f"_{self.papel}")()

    def _carta(self):
        # Lo que pide la carta pública al abrirse (CartaDigitalPage): categorías con caché y recomendado sin caché.
        sede_id = random.choice(SEDE_IDS)
        self.client.get(f"/api/categorias?sede_id={sede_id}", name="carta/categorias")
        self.client.get(f"/api/recomendado-del-dia?sede_id={sede_id}", name="carta/recomendado")

    def _seguimiento(self):
        if not _pedidos_creados:
            return  # todavía no hay pedidos creados en este proceso
        codigo, token = random.choice(_pedidos_creados)
        self.client.get(
            f"/api/pedidos/estado/{codigo}", headers={"X-Seguimiento-Token": token}, name="pedidos/estado"
        )

    def _cocina(self):
        token = _cocina.token(self)
        if not token:
            return
        with self.client.get(
            "/api/cocina/pedidos",
            headers={"Authorization": f"Bearer {token}"},
            name="cocina/pedidos",
            catch_response=True,
        ) as respuesta:
            if respuesta.status_code == 200:
                respuesta.success()
                return
            respuesta.failure(f"estado {respuesta.status_code}")
            if respuesta.status_code == 401:
                _cocina.invalidar()
