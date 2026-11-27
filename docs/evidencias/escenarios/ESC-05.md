# ESC-05 · Socket.IO con dos réplicas

**26/11/2026 · PARCIAL en entorno local.**

Se usó el perfil `socketio-multireplica` en proyectos Docker descartables con dos réplicas de `raiz-andina-backend:carga`, Redis compartido y MySQL 8.0 con base `raiz_andina_e2e`. Se verificó la base por HTTP en las dos réplicas antes de sembrar o iniciar sesión, y por SQL en el proceso de siembra. Los proyectos usaron puertos de loopback, credenciales temporales en memoria y un archivo de entorno temporal vacío.

Comandos del perfil y del verificador. El orquestador preparó `$compose` con el nombre del proyecto temporal, la configuración del perfil y los puertos. También configuró las URL de ambas réplicas y las credenciales temporales en sus procesos.

```powershell
docker @compose up --no-build --wait --wait-timeout 150 backend backend-replica
docker @compose --profile seed run --rm -T seed python -c $semillaConGuarda
python backend\scripts\verificar_socketio_multireplica.py
docker @compose --profile seed down --volumes
```

- **7:10:03 p. m.** El verificador terminó con código **0**. El propio script solo devuelve 0 tras recibir el evento del pedido cancelado desde la réplica 2 en el cliente conectado a la réplica 1. Un fallo de codificación del orquestador impidió conservar la línea de salida de ese intento.
- Un arranque posterior se detuvo antes de ejecutar el verificador. El contenedor temporal de migración salió con código **1**.
- **7:13:42 p. m.** El proyecto `raiz-andina-esc05-a205079d` usó los puertos de loopback 58982 y 58983. El verificador volvió a terminar con código **0** y se conservó la salida.

```text
Salida ESC-05: 0
OK: pedido_actualizado cruzó de la réplica 2 a la réplica 1 mediante Redis.
```

La comprobación básica usó una cancelación de administrador. Queda por medir el porcentaje de entregas y el p95 con cambios de Cocina entre réplicas bajo carga. El último proyecto temporal contenía 91 filas, incluida una fila de pedido. Los proyectos temporales se apagaron y sus volúmenes se eliminaron. La comparación antes y después del proyecto de carga confirmó que conservó sus contenedores, fechas de inicio y conteos.
