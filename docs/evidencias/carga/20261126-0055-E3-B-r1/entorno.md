# Entorno de la corrida 20261126-0055-E3-B-r1

Resultados validos solo en entorno local. Inicio: 2026-11-26 12:57:35 AM -05:00.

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
- Commit: 0b6d8d9 (entradas sin commit: 43)

## Etapa y configuracion

- Etapa E3: 200 estables (5 min), rampa 200 a 1000 en 10 min y 10 min sostenidos (forma_e3.py)
- Duracion prevista: 1540 s
- Generador: 1 maestro y 2 workers de Locust en la misma laptop
- Servidor: B: gunicorn gthread, 4 workers x 8 hilos (solo carga HTTP; no es la desplegada)
- Comando del backend: ["gunicorn","--bind","0.0.0.0:5000","--worker-class","gthread","--workers","4","--threads","8","run:app"]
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

- Fin: 2026-11-26 01:25:43 AM -05:00
- Codigo de salida de Locust: 0

### CPU del generador (100 % = un nucleo)

- maestro-3140: CPU maxima 0.0 %, racha maxima >= 85 %: 0 muestras
- maestro-11788: CPU maxima 0.6 %, racha maxima >= 85 %: 0 muestras
- maestro-18452: CPU maxima 34.8 %, racha maxima >= 85 %: 0 muestras
- maestro-23500: CPU maxima 0.3 %, racha maxima >= 85 %: 0 muestras
- maestro-25656: CPU maxima 55.2 %, racha maxima >= 85 %: 0 muestras
- maestro-33340: CPU maxima 55.9 %, racha maxima >= 85 %: 0 muestras

Sin motivos automaticos de invalidez. Los veredictos por escenario quedan pendientes de revision.
