# Pruebas de carga con Locust

Carga sobre la API de Raíz Andina: carta pública, creación y seguimiento de pedidos, tablero de cocina y límite de
login. No son parte de `pytest` ni de CI y **nunca** deben apuntar a `raiz_andina_dev`, `raiz_andina_verif` ni a
producción. Los resultados valen solo para el **entorno local**.

> **Antes de medir:** conecta la laptop a la corriente, usa el plan de energía de alto rendimiento, evita que se
> suspenda y cierra las aplicaciones pesadas (navegadores, IDE, máquinas virtuales). Con batería la CPU se limita y la
> corrida no es comparable.

## Archivos

| Archivo | Para qué |
|---|---|
| `locustfile.py` | Carta, pedidos, seguimiento y cocina |
| `locustfile_login.py` | L1: fuerza bruta de login (ESC-10) |
| `forma_e3.py`, `forma_e4.py` | Formas de carga de E3 y E4 |
| `barrera.py` | Exige `database == "raiz_andina_e2e"` en cada proceso antes de enviar tráfico |
| `docker-compose.carga.yml`, `docker-compose.carga-b.yml` | Entorno de carga, configuración A y variante B |
| `.env.example` | Variables del entorno de carga (copiar a `.env`) |
| `sembrar_datos_carga.py` | Productos y pedidos de cocina |
| `muestrear_recursos.py` | `docker stats` y CPU del generador |
| `verificar_corrida.py` | Aciertos de caché y 201 frente a filas |
| `correr-s0.ps1` | S0 completo (levanta el entorno de carga y guarda el borrador) |
| `correr-etapa.ps1` | Una corrida completa de E1–E4, R1 o L1 |
| `requirements.txt` | `locust==2.44.4` (MIT) |

## 1. Entorno de prueba

Proyecto Compose aparte (`raiz-andina-carga`) con MySQL 8 y volumen propios, Redis 7, API, worker y scheduler; sin
frontend. La API se publica solo en `127.0.0.1`. Corre con `FLASK_ENV=development` porque `DB_NAME_OVERRIDE` solo se
acepta ahí: **no es una prueba de producción**. Correo en archivo, Sentry vacío y credenciales ficticias.

| Config. | Servidor | Uso |
|---|---|---|
| **A** | gunicorn gthread, 1 worker × 8 hilos (Dockerfile) | Es la desplegada: de aquí sale el veredicto |
| **B** | 4 workers × 8 hilos (`docker-compose.carga-b.yml`) | Comparación, solo HTTP |

Preparación (PowerShell, desde la raíz del repositorio). Crea `loadtests/.env` a partir del ejemplo y reemplaza todos
los marcadores; **no** reutilices claves de otros entornos.

```powershell
Set-Location "<RUTA-DEL-REPOSITORIO>"
python -m pip install -r loadtests/requirements.txt
if (-not (Test-Path loadtests/.env)) { Copy-Item loadtests/.env.example loadtests/.env }
notepad loadtests/.env
```

Define en cada ventana el comando base (puerto 5000 libre y Docker Desktop iniciado). Para la configuración B agrega
`"-f", "loadtests/docker-compose.carga-b.yml"` al final de la lista.

```powershell
$dc = @("compose", "-p", "raiz-andina-carga", "--env-file", "loadtests/.env", "-f", "docker-compose.yml", "-f", "loadtests/docker-compose.carga.yml")
docker @dc build backend
docker @dc up -d backend worker
$salud = $null
foreach ($i in 1..60) { try { $salud = Invoke-RestMethod http://127.0.0.1:5000/api/health; break } catch { Start-Sleep -Seconds 2 } }
if ($salud.database -ne "raiz_andina_e2e") { throw "La API no es la de carga: detente aquí." }
```

## 2. Datos de prueba

Solo después de que la comprobación anterior pase:

```powershell
docker @dc --profile seed run --rm seed
docker @dc --profile datos run --rm datos-carga
```

- El `seed` crea 3 sedes y las cuentas de demostración (sus claves están en `backend/seed.py`).
- `datos-carga` deja por sede 50 productos sin imágenes (40–60 con `CARGA_PRODUCTOS_POR_SEDE`), el «Producto de carga»
  y 24 pedidos en cocina (20–30 con `CARGA_PEDIDOS_COCINA`).
- El KDS muestra pedidos `RECIBIDO`, `EN_PREPARACION` y `LISTO` con pago confirmado (o pedidos en mesa enviados).
- Los pedidos que crea la prueba quedan sin pagar y el worker los cancela al vencer el plazo: es esperado.
- Para empezar de cero (borra **solo** el volumen del proyecto de carga): `docker @dc down -v` y repite desde `up`.

## 3. Etapas

| Etapa | Usuarios (`-u` incluye los 10 de pedidos) | Comando propio | Duración |
|---|---|---|---|
| S0 humo | 20 | `-u 20 -r 5 -t 2m` | 2 min |
| E1 | 100 | `-u 100 -r 5 -t 620s` | ~10 min |
| E2 | 500 | `-u 500 -r 5 -t 700s` | ~12 min |
| E3 (ESC-04) | 200 → 1 000 | `-f loadtests/locustfile.py,loadtests/forma_e3.py` | ~26 min |
| E4 estrés | 1 000 → 2 000 | `-f loadtests/locustfile.py,loadtests/forma_e4.py` | ≤ 29 min |
| R1 (ESC-07) | 100 | `-u 100 -r 5 -t 680s`; Redis detenido 5 min tras 3 min normales | ~11 min |
| L1 (ESC-10) | 1 | `-f loadtests/locustfile_login.py -u 1 -r 1 -t 2m` | 2 min |

El plan pide repetir E1 y E3 tres veces (informar mediana y rango); hasta el 26/11/2026 solo hay una repetición.
Ejecuta L1 sola y espera un minuto antes de la siguiente corrida: comparte el límite de login por IP.

### Forma recomendada: los guiones

Desde la raíz del repositorio, con `loadtests/.env` ya creado. Piden las claves sin mostrarlas.

```powershell
powershell -ExecutionPolicy Bypass -File loadtests/correr-s0.ps1
powershell -ExecutionPolicy Bypass -File loadtests/correr-etapa.ps1 -Etapa E1 -Config A -Repeticion 1
powershell -ExecutionPolicy Bypass -File loadtests/correr-etapa.ps1 -Etapa E3 -Config A -Repeticion 1 -Workers 2
```

`correr-etapa.ps1` construye la imagen y, salvo en L1, **borra el volumen del proyecto de carga** y vuelve a sembrarlo.
En R1 detiene e inicia Redis y anota `fases.csv`. Guarda todo en `loadtests/resultados/<fecha>-<etapa>-<config>[-r<n>]`.
E3 y E4 aceptan `-Workers` de 2 a 4 (las corridas registradas usaron 2). Los apartados siguientes describen los pasos
a mano.

### R1 y el cortocircuito de Redis

Desde el 25/11/2026 el cliente Redis de la API usa tiempos de espera de 0.5 s y un cortocircuito de 5 s
(`REDIS_SOCKET_TIMEOUT_S`, `REDIS_SOCKET_CONNECT_TIMEOUT_S`, `REDIS_CORTOCIRCUITO_VENTANA_S`; ver
`docs/notas-divergencias-specs.md` §36.2). El Compose de carga no las pasa: rigen los valores por defecto. Una corrida
R1 solo refleja el cambio si la imagen se reconstruyó después. A mano, desde otra ventana con `$dc` definido:
`docker @dc stop redis` y, cinco minutos después, `docker @dc start redis`.

### Variables de la corrida

```powershell
$env:LOADTEST_KDS_EMAILS = "cocina.sede1@raizandina.pe,cocina.sede2@raizandina.pe,cocina.sede3@raizandina.pe"
$env:LOADTEST_KDS_PASSWORD = (Read-Host "Clave de cocina del seed" -MaskInput)
$env:LOADTEST_ADMIN_EMAIL = "superadmin@raizandina.pe"
$env:LOADTEST_ADMIN_PASSWORD = (Read-Host "Clave de superadministrador del seed" -MaskInput)
```

`-MaskInput` requiere PowerShell 7. Otras variables (sedes, tasa de pedidos, esperas, tope de cocina) están
documentadas al inicio de `locustfile.py`.

### Una corrida completa

Cambia `$etapa` y las opciones de carga según la tabla.

```powershell
$etapa = "S0"; $config = "A"
$corrida = "$(Get-Date -Format 'yyyyMMdd-HHmm')-$etapa-$config"
$carpeta = "loadtests/resultados/$corrida"
New-Item -ItemType Directory -Force $carpeta | Out-Null
$env:LOADTEST_CORRIDA = $corrida
$env:LOADTEST_SALIDA = (Resolve-Path $carpeta).Path
$env:LOADTEST_PROCESOS = "1"
python loadtests/verificar_corrida.py cache --salida "$carpeta/cache_antes.json"
$raiz = (Get-Location).Path
$muestreo = Start-Job -ScriptBlock { param($r, $c) Set-Location $r; python loadtests/muestrear_recursos.py --salida "$c/recursos.csv" --duracion 150 } -ArgumentList $raiz, $carpeta
locust -f loadtests/locustfile.py --host http://127.0.0.1:5000 --headless -u 20 -r 5 -t 2m --csv "$carpeta/locust" --csv-full-history --html "$carpeta/reporte.html" --logfile "$carpeta/consola.txt"
"Código de salida de Locust: $LASTEXITCODE"
Wait-Job $muestreo | Receive-Job
python loadtests/verificar_corrida.py cache --salida "$carpeta/cache_despues.json"
python loadtests/verificar_corrida.py resumen --carpeta $carpeta --corrida $corrida
```

Ajusta `--duracion` del muestreo a la duración de la etapa más 30 s. Código de salida 0 = sin fallos, 1 = hubo
peticiones fallidas (revisar el informe), 2 = la barrera detuvo la corrida.

### Varios procesos (1 000 usuarios o más)

En Windows `--processes` no funciona: se lanza un maestro y de 2 a 4 workers. Define `$env:LOADTEST_PROCESOS` igual al
número de workers **antes** de lanzarlos (heredan las variables).

```powershell
$env:LOADTEST_PROCESOS = "4"
$raiz = (Get-Location).Path
1..4 | ForEach-Object { Start-Process locust -WorkingDirectory $raiz -ArgumentList "-f loadtests/locustfile.py,loadtests/forma_e3.py --worker" -WindowStyle Minimized }
locust -f loadtests/locustfile.py,loadtests/forma_e3.py --master --expect-workers 4 --host http://127.0.0.1:5000 --headless --csv "$carpeta/locust" --csv-full-history --html "$carpeta/reporte.html" --logfile "$carpeta/consola.txt"
```

Con 4 workers hay 4 inicios de sesión de cocina, por debajo del límite de 5 por minuto: no uses más de 4 y deja pasar
un minuto después de `verificar_corrida.py cache`, que también inicia sesión.

## 4. Evidencia

Los borradores quedan en `loadtests/resultados/` (ignorada por Git). La evidencia que se versiona se copia a
`docs/evidencias/carga/<nombre-de-corrida>/` después de revisar que no tenga secretos:

| Archivo | Origen |
|---|---|
| `entorno.md` | A mano: equipo, versiones, configuración, límites, mezcla y variables usadas (sin claves) |
| `locust_*.csv`, `reporte.html`, `consola.txt` | Locust |
| `recursos.csv` | `muestrear_recursos.py` |
| `cache_antes.json`, `cache_despues.json`, `verificacion.md` | `verificar_corrida.py` |
| `fases.csv` (solo R1) | `correr-etapa.ps1` |

`codigos_*.txt` (de `locustfile.py`) y `consola_worker_*.txt` se quedan en el borrador.

El resumen va en `docs/evidencias/carga/RESUMEN.md`. Conserva también las corridas fallidas. Antes de versionar, revisa
que no haya claves, tokens ni cadenas de conexión.

## 5. Cómo interpretar

- **Validez:** informa peticiones/s además de usuarios. Si un proceso de Locust supera ~85–90 % de un núcleo o Locust
  avisa de CPU alta, la corrida es `NO CONCLUYENTE`.
- Los usuarios esperan cada respuesta: un servidor lento reduce la carga ofrecida. Comprueba que `pedidos/crear` se
  mantenga cerca de 0.83 peticiones/s (50 por minuto).
- p95 de ESC-01 se lee en `carta/categorias` (usa caché); `carta/recomendado` no tiene caché y se informa aparte.
- ESC-04 no incluye autoescalado y ESC-10 se prueba desde una sola IP: como máximo `PARCIAL`.
- 429 en `auth/login-kds`: demasiados inicios de sesión en un minuto. 422 en `pedidos/crear`: producto o sede no
  disponibles.
- La página de recojo (`TakeawayPage`) pide categorías sin `sede_id`, una ruta sin caché que estas pruebas no miden.
- El tiempo real (Socket.IO) no se prueba aquí; ver `backend/scripts/verificar_socketio_multireplica.py`.

## Al terminar

```powershell
docker @dc down
Remove-Item Env:LOADTEST_* -ErrorAction SilentlyContinue
```
