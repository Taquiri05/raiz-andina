# ESC-03 · Estado del pedido en tiempo real

**26/11/2026, 7:07:52–7:08:00 p. m. (Lima) · CUMPLE en entorno local para la latencia Socket.IO medida.**

Un backend Flask-SocketIO en modo `threading`, Redis simulado y una instancia MySQL 8.0.46 descartable. Se verificó `database = raiz_andina_e2e` en `GET /api/health` y con `SELECT DATABASE()` antes de preparar datos. Se usaron una cuenta de Cocina, una de cliente y diez pedidos pagados en `RECIBIDO`. Las 100 conexiones usaron la cuenta cliente y confirmaron la suscripción antes de cada cambio.

Comando desde el directorio `backend/` de la copia aislada. El proceso recibió las credenciales temporales por entrada estándar.

```powershell
$pedidos = 1..10
$credencialesTemporales | python -u scripts\medir_latencia_socketio.py --url http://127.0.0.1:49772 --cocina-email esc03-cocina@example.invalid --cliente-email esc03-cliente@example.invalid --clientes 100 --transporte websocket --credenciales-stdin --pedido-id @pedidos
```

Se midió desde justo antes del `PATCH` de Cocina hasta la recepción del evento `pedido_actualizado` en cada cliente. Se calculó la mediana y los percentiles p95 y p99 por rango más próximo. Código de salida **0**.

```text
Conexiones: 100; transporte: websocket
Ronda 1: 100/100 eventos recibidos.
Ronda 2: 100/100 eventos recibidos.
Ronda 3: 100/100 eventos recibidos.
Ronda 4: 100/100 eventos recibidos.
Ronda 5: 100/100 eventos recibidos.
Ronda 6: 100/100 eventos recibidos.
Ronda 7: 100/100 eventos recibidos.
Ronda 8: 100/100 eventos recibidos.
Ronda 9: 100/100 eventos recibidos.
Ronda 10: 100/100 eventos recibidos.
Entregas: 1000/1000. Meta de p95: 2000 ms.
p50=56.32 ms; p95=73.27 ms; p99=76.15 ms
```

El primer intento devolvió código 2 al conectar Socket.IO y persistió cero cambios de estado. La medición anterior se ejecutó en otra instancia descartable con el origen local del cliente habilitado. Quedaron **0 filas** de ambos intentos después de apagar y eliminar las instancias. La medición cubre la entrega del evento en una sola instancia local con WebSocket. Quedan fuera el renderizado en pantalla, el flujo del administrador y la red de producción.
