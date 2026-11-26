"""Etapa E3 (ESC-04): 200 usuarios estables y rampa de 200 a 1000 en 10 minutos; después, 10 minutos sostenidos.

    locust -f loadtests/locustfile.py,loadtests/forma_e3.py --host http://127.0.0.1:5000 --headless

Con una forma de carga, `-u`, `-r` y `-t` no se usan. Duración total aproximada: 25 min 40 s.
"""
from __future__ import annotations

from locust import LoadTestShape

SUBIDA_INICIAL_S = 40      # 0 → 200 a 5 usuarios/s
ESTABLE_S = 5 * 60         # 200 estables
RAMPA_S = 10 * 60          # 200 → 1000 (~1.33 usuarios/s)
SOSTENIDO_S = 10 * 60      # 1000 sostenidos


class FormaE3(LoadTestShape):
    def tick(self):
        t = self.get_run_time()
        if t < SUBIDA_INICIAL_S + ESTABLE_S:
            return 200, 5
        t -= SUBIDA_INICIAL_S + ESTABLE_S
        if t < RAMPA_S:
            return 200 + int(800 * t / RAMPA_S), 5
        if t < RAMPA_S + SOSTENIDO_S:
            return 1000, 5
        return None
