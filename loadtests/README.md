# Pruebas de carga con Locust

Escenarios de carga de la API de Raíz Andina: **carta**, **pedido** y **tablero de cocina (KDS)**. Viven en
`loadtests/locustfile.py`. No son parte de `pytest` ni de CI y **nunca** deben apuntar a `raiz_andina_dev`,
`raiz_andina_verif` ni a producción.

## Barrera de seguridad

Antes de generar tráfico, el archivo consulta `GET /api/health` y exige `database == "raiz_andina_e2e"` (el campo solo
existe cuando la API corre con `DB_NAME_OVERRIDE`, es decir, la instancia E2E del proyecto). Si falta o no coincide, la
corrida se detiene con código de salida 2 y **cero peticiones** a la API (verificado contra un servidor de prueba que
informa otra base o ninguna). Los usuarios y la clave de cocina llegan por variables de entorno; no se guardan en el
repositorio.

## Escenarios

| Clase (peso) | Qué hace | Endpoints |
| --- | --- | --- |
| `ClienteCarta` (10) | Navega la carta pública de la sede: categorías, carta completa y una categoría al azar. | `GET /api/categorias`, `GET /api/platillos` |
| `ClientePedido` (2) | Crea un pedido de recojo como invitado (sin login, por eso no choca con el límite de login) y consulta su estado con el token de seguimiento. Sin `LOADTEST_PRODUCTO_ID` no escribe nada. | `POST /api/pedidos`, `GET /api/pedidos/estado/{codigo}` |
| `CocinaKds` (1) | Lee el tablero de cocina de la sede. Solo lectura: no avanza ni cancela pedidos. Un único login compartido por todos los usuarios virtuales. | `GET /api/cocina/pedidos` |

El tiempo real (Socket.IO) **no** forma parte de estos escenarios: la propagación entre réplicas se comprueba con
`backend/scripts/verificar_socketio_multireplica.py`.

## Preparación

1. Cierra cualquier otro proceso en los puertos 5000 y 5173, y levanta el entorno E2E con tu script habitual
   (`levantar-e2e.ps1`). Reinicia antes la base E2E para partir de datos conocidos.
2. Elige datos de la base E2E: la sede (`LOADTEST_SEDE_ID`, por defecto 1), un producto activo de esa sede
   (`LOADTEST_PRODUCTO_ID`) y la cuenta de cocina de esa sede (`LOADTEST_KDS_EMAIL`, `LOADTEST_KDS_PASSWORD`).
3. Para volúmenes altos sube los límites de la API **solo en el proceso E2E** (por ejemplo `RATELIMIT_LOGIN`); los
   valores por defecto son los de producción. Los pedidos creados quedan en la base E2E; reiníciala al terminar.
4. Locust no forma parte de las dependencias de la aplicación. Instálalo en un entorno aparte (`pip install locust`);
   proponer un `requirements` de pruebas de carga requiere aprobación previa.

## Ejecución (PowerShell)

Desde la raíz del repositorio (la ruta tiene espacios: usa `Set-Location` con comillas, no la pases a `Start-Process`):

```powershell
Set-Location "<RUTA-DEL-REPOSITORIO>"
$env:LOADTEST_SEDE_ID = "1"
$env:LOADTEST_PRODUCTO_ID = "<ID-DE-PRODUCTO-ACTIVO>"
$env:LOADTEST_KDS_EMAIL = "<CORREO-DE-COCINA-E2E>"
$env:LOADTEST_KDS_PASSWORD = "<CLAVE-DE-COCINA-E2E>"
locust -f loadtests/locustfile.py --host http://127.0.0.1:5000
```

Abre `http://localhost:8089` para la interfaz de Locust. Sin interfaz (los números son orientativos):

```powershell
locust -f loadtests/locustfile.py --host http://127.0.0.1:5000 --headless -u 100 -r 10 -t 10m --csv loadtests/resultados/carga-100
```

Perfiles sugeridos, siempre desde una base E2E reiniciada: 100 usuarios durante 10 min, 500 durante 15 min y 1000
durante 20 min (`-r` = usuarios nuevos por segundo; empieza con 10). La carpeta `loadtests/resultados/` no se versiona.

## Qué registrar

p50, p95 y p99 por endpoint (los nombres de la tabla de Locust son `carta/*`, `pedidos/*` y `cocina/pedidos`), tasa de
errores HTTP, solicitudes por segundo sostenidas, CPU y memoria de la API y del worker, conexiones a MySQL y Redis,
cola de RQ y, si se mide, la latencia de Socket.IO. Anota la fecha, el commit, el número de réplicas y los límites de la
API usados. Una prueba de carga **no** autoriza a usar desarrollo ni producción: repetir en un entorno de preproducción
requiere decisión aparte.

## Cómo interpretar

- Errores 429 en `pedidos/crear` o `auth/login`: es el limitador funcionando; baja la tasa o sube el límite solo en E2E.
- Errores 409 `SEDE_INACTIVA` o 422: el producto o la sede elegidos no están activos en la base E2E.
- Un `p95` que crece con los usuarios sin que suba el CPU suele indicar espera de conexiones a MySQL o Redis.
