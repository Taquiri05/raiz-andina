# Entorno de la corrida 20261125-2350-R1-A-r2

Resultados validos solo en entorno local. Inicio: 2026-11-25 11:52:29 PM -05:00.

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

- Etapa R1: ESC-07: 100 usuarios; 3 min normal, 5 min sin Redis y 3 min de recuperacion
- Duracion prevista: 680 s
- Generador: un proceso de Locust
- Servidor: A: gunicorn gthread, 1 worker x 8 hilos (la del Dockerfile)
- Comando del backend: ["gunicorn","--bind","0.0.0.0:5000","--worker-class","gthread","--workers","1","--threads","8","run:app"]
- Base: volumen recreado y sembrado antes de la corrida

## Limites

- RATELIMIT_LOGIN: 5 por minuto por IP; RATELIMIT_RECUPERAR: 3 por minuto
- SQLAlchemy: valores por defecto (pool 5 + 10 de desborde por worker de gunicorn)
- Gunicorn gthread: 1000 conexiones por worker (valor por defecto)
- Tiempo de espera de Locust por peticion: 30 s

## Mezcla y supuestos

- 10 usuarios de pedidos (incluidos en el total) crean 50 pedidos por minuto entre 3 sedes.
- Visitantes: de cada 50, 45 carta, 4 seguimiento y 1 cocina (tope total 20). La mezcla es un supuesto del proyecto.
- Esperas: carta 2-6 s (2 peticiones por visita), seguimiento 2-5 s, cocina 1-2 s.
- Datos: 50 productos y 24 pedidos en cocina por sede, sin imagenes.
- Generador, API, MySQL y Redis comparten la laptop. Sin pagos reales ni Socket.IO.
- Criterio de generador saturado: un proceso de Locust >= 85 % de un nucleo en 3 muestras seguidas (cada 5 s), o aviso de CPU de Locust.

## Resultado de la ejecucion

- Fin: 2026-11-26 12:06:14 AM -05:00
- Codigo de salida de Locust: 0

### CPU del generador (100 % = un nucleo)

- local-15836: CPU maxima 0.0 %, racha maxima >= 85 %: 0 muestras
- local-27072: CPU maxima 25.7 %, racha maxima >= 85 %: 0 muestras

### Fases de R1 (segundos desde el inicio de Locust)

- 0 s (2026-11-25 11:53:38 PM -05:00): inicio de Locust (rampa)
- 21 s (2026-11-25 11:53:59 PM -05:00): normal (100 usuarios)
- 201 s (2026-11-25 11:56:59 PM -05:00): orden de detener Redis
- 202 s (2026-11-25 11:56:59 PM -05:00): Redis detenido
- 502 s (2026-11-26 12:02:00 AM -05:00): orden de iniciar Redis
- 503 s (2026-11-26 12:02:00 AM -05:00): recuperacion (Redis iniciado)
- 682 s (2026-11-26 12:05:00 AM -05:00): fin de Locust
- Contenedores en ejecucion al terminar: backend mysql redis worker

Sin motivos automaticos de invalidez. Los veredictos por escenario quedan pendientes de revision.
