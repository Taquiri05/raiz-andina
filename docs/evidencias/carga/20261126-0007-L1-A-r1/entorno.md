# Entorno de la corrida 20261126-0007-L1-A-r1

Resultados validos solo en entorno local. Inicio: 2026-11-26 12:08:12 AM -05:00.

## Hardware y versiones

- CPU: AMD Ryzen 7 5800H with Radeon Graphics (8 nucleos, 16 hilos)
- RAM: 15.4 GB
- Sistema: Microsoft Windows 11 Home Single Language 10.0.26300
- Alimentacion: Online
- Docker (servidor): 28.0.4
- Recursos de Docker (CPUs | bytes de memoria): 16 | 8013561856
- Docker Compose: 2.34.0-desktop.1
- Python: Python 3.13.1
- Locust: locust 2.44.4 from <ruta-de-usuario>\AppData\Local\Programs\Python\Python313\Lib\site-packages\locust (Python 3.13.1)
- Commit: 0b6d8d9 (entradas sin commit: 42)

## Etapa y configuracion

- Etapa L1: ESC-10: 100 intentos de login por minuto desde una IP durante 2 min
- Duracion prevista: 120 s
- Generador: un proceso de Locust
- Servidor: A: gunicorn gthread, 1 worker x 8 hilos (la del Dockerfile)
- Comando del backend: ["gunicorn","--bind","0.0.0.0:5000","--worker-class","gthread","--workers","1","--threads","8","run:app"]
- Base: no recreada (la etapa no crea pedidos)

## Limites

- RATELIMIT_LOGIN: 5 por minuto por IP; RATELIMIT_RECUPERAR: 3 por minuto
- SQLAlchemy: valores por defecto (pool 5 + 10 de desborde por worker de gunicorn)
- Gunicorn gthread: 1000 conexiones por worker (valor por defecto)
- Tiempo de espera de Locust por peticion: 30 s

## Mezcla y supuestos

- Un solo usuario con una cuenta inexistente, 100 intentos por minuto.
- Generador, API, MySQL y Redis comparten la laptop. Sin pagos reales ni Socket.IO.
- Criterio de generador saturado: un proceso de Locust >= 85 % de un nucleo en 3 muestras seguidas (cada 5 s), o aviso de CPU de Locust.

## Resultado de la ejecucion

- Fin: 2026-11-26 12:10:21 AM -05:00
- Codigo de salida de Locust: 0

### CPU del generador (100 % = un nucleo)

- local-13768: CPU maxima 0.0 %, racha maxima >= 85 %: 0 muestras
- local-18424: CPU maxima 25.7 %, racha maxima >= 85 %: 0 muestras

Sin motivos automaticos de invalidez. Los veredictos por escenario quedan pendientes de revision.
