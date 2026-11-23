# Reportes de ventas - Paso 27 (27a, 27b y 27c)

## Endpoint

GET /api/admin/reportes/ventas?desde=AAAA-MM-DD&hasta=AAAA-MM-DD&sede_id=N

Requiere SUPER_ADMIN o ADMIN_SEDE. ADMIN_SEDE no puede cambiar de sede: un
sede_id ajeno responde 404. SUPER_ADMIN puede omitirlo para consolidado o
elegir una sede, incluso inactiva. Las fechas son inclusivas, se deben enviar
juntas y admiten hasta 366 dias. Sin fechas se usan los ultimos 30 dias Lima.

La respuesta contiene resumen, por_dia con ceros, por_metodo, por_producto
(maximo 10), por_sede para SUPER_ADMIN, rango y generado_en. Los montos son
textos de dos decimales y Cache-Control es no-store. En el consolidado de
todas las sedes, por_producto agrupa por nombre, suma unidades y subtotal y
usa producto_id nulo porque no existe un producto único de referencia; al
elegir una sede conserva producto_id y una fila por producto de esa sede.

## Exportación

GET /api/admin/reportes/ventas/exportar?desde=AAAA-MM-DD&hasta=AAAA-MM-DD&sede_id=N&formato=xlsx|pdf

Tiene los mismos roles, rango y alcance que el endpoint de pantalla. Excel y
PDF se generan desde exactamente el mismo resumen D1: no hacen otra consulta
de ventas. La exportación incluye todos los productos del rango (la pantalla
mantiene un top 10) y el comparativo por sede solo en el alcance global.

Las celdas de texto de Excel que comienzan con `=`, `+`, `-` o `@` se prefijan
con apóstrofo para que no se interpreten como fórmulas. La descarga registra
una auditoría `EXPORTAR/reportes` con usuario, sede, fechas, formato y modo;
nunca guarda montos, productos ni filas vendidas.

Los montos del XLSX son números (no texto) con formato visible `S/ #,##0.00`;
cantidades usan `#,##0`. El PDF usa la misma presentación monetaria, alinea
los importes a la derecha y repite cabeceras si una tabla larga pasa de página.

Los rangos de hasta 31 días se descargan directamente. Para un rango de 32 a
366 días el navegador crea una solicitud `POST
/api/admin/reportes/ventas/exportar/solicitudes`, que devuelve 202. RQ genera
el mismo Excel/PDF D1, guarda el contenido en Redis por una hora y emite
`reporte_exportacion_actualizado` a la sala Socket.IO privada de quien lo
pidió. Se consulta `GET .../solicitudes/{id}` y se descarga con `GET
.../solicitudes/{id}/descargar`. Solo el mismo usuario puede leer o descargar:
una solicitud ajena o expirada responde 404. Si Redis/RQ no está disponible,
la creación responde 503 con `codigo: COLA_NO_DISPONIBLE`.

`ADMIN_SEDE` queda forzado a su sede también en este flujo. La auditoría se
registra al terminar como `EXPORTAR/reportes` y conserva únicamente sede,
fechas, formato y modo: nunca guarda montos, filas ni contenido del archivo.

### Estados de una exportación larga

La pantalla muestra `PENDIENTE` como «Generando reporte…», `LISTO` con un
botón de descarga, `ERROR` con el mensaje disponible y `EXPIRADO` cuando el
resultado ya no existe. Los avisos de generación y disponibilidad son regiones
de estado anunciadas de forma educada a lectores de pantalla. El resultado dura
una hora; la expiración, el identificador inexistente y el acceso de otro
usuario no revelan si el archivo existió.

## Regla de negocio

Una venta es un pago confirmado con fecha de confirmacion, sin reembolso ni
marca por devolver y con pedido no cancelado. El dinero va a la fecha de cada
pago. La cantidad de ventas y los productos van solo al primer pago valido
del pedido. Reembolsos usan reembolsado_at; cancelaciones usan
estado_cambiado_at.

## Pantallas, accesibilidad y pruebas

/super-admin/reportes muestra consolidado, selector de sedes y comparativo
que marca inactivas. /admin/sede/reportes fuerza su sede. Ambas tienen rango,
accesos 7/30 dias, tarjetas, SVG accesible, tablas, descargas Excel/PDF y
estados de carga, vacio y error.

El spec frontend/e2e/paso27-dashboard-reportes.spec.js crea pedidos reales
confirmados y pendientes, reembolsa uno, cancela otro con el cliente
propietario y comprueba interfaz, selector y permisos. El mecanismo existente
reinicia solo raiz_andina_e2e.

La gráfica SVG tiene nombre accesible y una tabla equivalente para lectores de
pantalla con todos los días del rango. Para rangos largos, la tabla se mantiene
completa aunque las etiquetas visuales se espacien. El gráfico se adapta al ancho y no
se desplaza (ver notas-divergencias-specs.md, «Reportes: dashboard mejorado»).

Cobertura principal:

* `backend/tests/unit/test_reportes_ventas.py` y
  `backend/tests/integration/test_reportes_ventas.py`: D1, roles, alcance por
  sede, agregados, exportación, auditoría y cola.
* `backend/tests/unit/test_exportaciones_reportes_async.py`: solicitud privada,
  cola no disponible y ausencia de estado huérfano.
* `backend/tests/unit/test_exportadores_reportes.py`: tipos numéricos, formatos
  XLSX, escape de fórmulas y formato/paginación de PDF.
* `frontend/e2e/paso27-dashboard-reportes.spec.js`: dashboard, accesibilidad,
  rango largo en segundo plano, descarga privada y estado expirado.
* `backend/scripts/verificar_totales_reportes.py`: contrasta el golden set con
  D1 para SUPER_ADMIN y ADMIN_SEDE.

## Capturas E2E protegidas

Antes de sembrar, autenticar o capturar, el backend se inicia con
DB_NAME_OVERRIDE, se consulta /api/health y se aborta salvo que devuelva
database igual a raiz_andina_e2e. El script ignorado
frontend/sondeo-paso27/capturar-reportes.mjs repite esa comprobacion antes de
su primer login.

~~~powershell
# Desde la raiz. Inicia el backend aislado, sin recargador.
$env:DB_NAME_OVERRIDE = "raiz_andina_e2e"
$env:USE_FAKE_REDIS = "1"
$env:SOCKETIO_MESSAGE_QUEUE = ""
$codigoServidor = "from app import create_app; from app.extensions import socketio; socketio.run(create_app('development'), host='127.0.0.1', port=5000, allow_unsafe_werkzeug=True, use_reloader=False)"
$backend = Start-Process -FilePath .\backend\venv\Scripts\python.exe -ArgumentList @("-c", $codigoServidor) -WorkingDirectory .\backend -WindowStyle Hidden -PassThru
Remove-Item Env:DB_NAME_OVERRIDE,Env:USE_FAKE_REDIS,Env:SOCKETIO_MESSAGE_QUEUE

$limite = (Get-Date).AddSeconds(30)
do {
  try { $salud = Invoke-RestMethod http://127.0.0.1:5000/api/health -TimeoutSec 2 } catch { $salud = $null }
  if ($salud.database -eq "raiz_andina_e2e") { break }
  Start-Sleep -Seconds 1
} while ((Get-Date) -lt $limite)
if ($salud.database -ne "raiz_andina_e2e") {
  Stop-Process -Id $backend.Id -Force -ErrorAction SilentlyContinue
  throw "Abortado: el backend no confirma raiz_andina_e2e."
}

.\backend\venv\Scripts\python.exe .\backend\scripts\reiniciar_base_e2e.py
.\backend\venv\Scripts\python.exe .\backend\scripts\sembrar_datos_ventas.py
Set-Location .\frontend
$env:VITE_API_URL = "http://127.0.0.1:5000/api"
$frontend = Start-Process -FilePath C:\Windows\System32\cmd.exe -ArgumentList @("/c", "npm run dev -- --host 127.0.0.1 --port 5173 --strictPort") -WorkingDirectory . -WindowStyle Hidden -PassThru
Remove-Item Env:VITE_API_URL
$limiteFrontend = (Get-Date).AddSeconds(30)
do {
  try { $frontendOk = (Invoke-WebRequest -UseBasicParsing http://127.0.0.1:5173 -TimeoutSec 2).StatusCode -eq 200 } catch { $frontendOk = $false }
  if ($frontendOk) { break }
  Start-Sleep -Seconds 1
} while ((Get-Date) -lt $limiteFrontend)
if (-not $frontendOk) {
  Stop-Process -Id $backend.Id,$frontend.Id -Force -ErrorAction SilentlyContinue
  throw "Abortado: el frontend no inicio."
}
node .\sondeo-paso27\capturar-reportes.mjs
Stop-Process -Id $backend.Id,$frontend.Id -Force -ErrorAction SilentlyContinue
~~~
