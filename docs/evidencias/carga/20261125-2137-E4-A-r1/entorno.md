# Entorno de la corrida 20261125-2137-E4-A-r1

Resultados validos solo en entorno local. Inicio: 2026-11-25 09:39:17 PM -05:00.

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
- Commit: 0b6d8d9 (entradas sin commit: 39)

## Etapa y configuracion

- Etapa E4: Escalones de 250 de 1000 a 2000, 5 min cada uno; corte si error > 10 % durante 1 min (forma_e4.py)
- Duracion prevista: 1700 s
- Generador: 1 maestro y 2 workers de Locust en la misma laptop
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

- Fin: 2026-11-25 10:10:06 PM -05:00
- Codigo de salida de Locust: 0

### CPU del generador (100 % = un nucleo)

- maestro-4332: CPU maxima 40.0 %, racha maxima >= 85 %: 0 muestras
- maestro-5652: CPU maxima 0.0 %, racha maxima >= 85 %: 0 muestras
- maestro-14564: CPU maxima 37.0 %, racha maxima >= 85 %: 0 muestras
- maestro-14724: CPU maxima 0.0 %, racha maxima >= 85 %: 0 muestras
- maestro-16472: CPU maxima 38.8 %, racha maxima >= 85 %: 0 muestras
- maestro-22308: CPU maxima 0.0 %, racha maxima >= 85 %: 0 muestras

- E4 no registro corte por errores.

Sin motivos automaticos de invalidez. Los veredictos por escenario quedan pendientes de revision.
