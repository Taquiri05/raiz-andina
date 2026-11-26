"""Etapa E4 (estrés): escalones de 250 usuarios, de 1000 a 2000, con 5 minutos sostenidos en cada uno.

    locust -f loadtests/locustfile.py,loadtests/forma_e4.py --host http://127.0.0.1:5000 --headless

Corte: si la tasa de error se mantiene por encima del 10 % durante 1 minuto (medida en ventanas de 10 s), la corrida
termina y deja el motivo en la consola. Es un criterio operativo para no seguir con la máquina saturada, no un umbral
de calidad. El punto de quiebre se lee en `locust_stats_history.csv`. Duración máxima aproximada: 28 min 20 s.
"""
from __future__ import annotations

import logging

from locust import LoadTestShape

registro = logging.getLogger("loadtests.e4")

ESCALONES = (1000, 1250, 1500, 1750, 2000)
TASA_SUBIDA = 10           # usuarios por segundo
SOSTENIDO_S = 5 * 60
UMBRAL_ERROR = 0.10
DURACION_CORTE_S = 60
VENTANA_S = 10


class FormaE4(LoadTestShape):
    def __init__(self) -> None:
        super().__init__()
        self.tramos = []  # (fin en segundos, usuarios)
        fin, anterior = 0.0, 0
        for usuarios in ESCALONES:
            fin += (usuarios - anterior) / TASA_SUBIDA + SOSTENIDO_S
            self.tramos.append((fin, usuarios))
            anterior = usuarios
        self._reiniciar()

    def _reiniciar(self) -> None:
        self.marca = (0.0, 0, 0)  # (segundo, peticiones, fallos) al inicio de la ventana
        self.segundos_en_exceso = 0.0
        self.cortado = False

    def reset_time(self):
        super().reset_time()
        self._reiniciar()

    def _exceso_sostenido(self, t: float) -> bool:
        inicio, peticiones_antes, fallos_antes = self.marca
        if t - inicio < VENTANA_S:
            return False
        total = self.runner.stats.total
        peticiones = total.num_requests - peticiones_antes
        fallos = total.num_failures - fallos_antes
        self.marca = (t, total.num_requests, total.num_failures)
        if peticiones > 0:
            if fallos / peticiones > UMBRAL_ERROR:
                self.segundos_en_exceso += t - inicio
            else:
                self.segundos_en_exceso = 0.0
        elif self.segundos_en_exceso:
            self.segundos_en_exceso += t - inicio  # ya fallaba y ahora no responde nada
        return self.segundos_en_exceso >= DURACION_CORTE_S

    def tick(self):
        t = self.get_run_time()
        if self.cortado:
            return None
        usuarios = next((u for fin, u in self.tramos if t < fin), None)
        if usuarios is None:
            return None
        if self._exceso_sostenido(t):
            self.cortado = True
            registro.error(
                "CORTE E4: error > %.0f %% durante %d s, en el escalón de %d usuarios (segundo %.0f).",
                UMBRAL_ERROR * 100, DURACION_CORTE_S, usuarios, t,
            )
            return None
        return usuarios, TASA_SUBIDA
