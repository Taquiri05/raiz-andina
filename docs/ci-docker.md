# CI y Docker Compose

Docker Compose es una alternativa de **desarrollo** al flujo local habitual (`venv` + MySQL local +
`redis-raiz-andina`): corre con `FLASK_ENV=development` (correo en archivos, usuarios de demostración con el perfil
`seed`). No es la forma de desplegar a producción; para eso ver `docs/despliegue.md`. No publica MySQL ni Redis: ambos solo se comunican por la
red interna con los servicios de la aplicación.

1. Copia `.env.example` a `.env` y sustituye **todos** los marcadores `<...>`: las contraseñas y claves
   (`MYSQL_PASSWORD`, `MYSQL_ROOT_PASSWORD`, `DATABASE_URL`, `SECRET_KEY`, `JWT_SECRET_KEY`) ya no tienen valor
   por defecto y `docker compose` se niega a arrancar si faltan. Si cambias `FRONTEND_HOST_PORT`, actualiza también
   `CORS_ORIGINS`, `FRONTEND_URL` y `VITE_API_URL`.
2. Comprueba que 5000 y 5173 estén disponibles y levanta el conjunto:

   ```sh
   docker compose -p raiz-andina-compose up --build -d
   ```

3. Para cargar los datos de demostración, ejecuta una sola vez:

   ```sh
   docker compose -p raiz-andina-compose --profile seed run --rm seed
   ```

   La API queda en `http://localhost:5000` y el frontend en
   `http://localhost:5173`. Para detener solo este proyecto:

   ```sh
   docker compose -p raiz-andina-compose down
   ```

El workflow `.github/workflows/ci.yml` corre en cada `push` y `pull_request`:
`backend-tests` ejecuta pytest (SQLite/fakeredis); `frontend-build` valida Vite;
`e2e` migra, siembra y ejecuta Playwright sin las tarjetas reales; `ci-ok` reúne
los tres checks requeridos. `e2e-mercadopago` ejecuta solo los tres casos `@mp`,
es opcional y no bloquea CI porque el sandbox puede ser intermitente.

En GitHub crea, en **Settings → Secrets and variables → Actions**, los secretos
`MP_PUBLIC_KEY`, `MP_ACCESS_TOKEN` y `MP_WEBHOOK_SECRET`. Sin ellos, el job de
Mercado Pago informa que se omitió y finaliza correctamente. Los secretos no se
imprimen ni se guardan en el repositorio. Los jobs E2E usan la configuración de producción con datos de prueba, por lo que
definen `PERMITIR_SEED_DEMO=1` (para que `seed.py` cree los usuarios de demostración) y `MAIL_BACKEND=archivo`; en un
despliegue real ninguna de las dos se define. El workflow manual `.github/workflows/cd.yml` corresponde al diseño Azure anterior. El flujo AWS pendiente de implementar se documenta en la [guía de despliegue](despliegue.md). `ci.yml` implementa CI.

## Socket.IO con dos réplicas

El backend usa `threading` con `simple-websocket` y Gunicorn `gthread` (un
worker y ocho hilos por contenedor). Gunicorn no ofrece afinidad de sesión
Socket.IO entre sus propios workers, por lo que se escala horizontalmente: las
réplicas comparten Redis como `message_queue` y el proxy de producción debe
mantener afinidad de sesión WebSocket.

Para comprobar la propagación real entre dos instancias locales, levanta el
backend normal (puerto 5000) y la réplica opcional (puerto 5001), siembra los
datos y ejecuta el script. El script conecta el cliente a la primera instancia
y cancela el pedido desde la segunda; debe imprimir `OK`.

```sh
docker compose --profile socketio-multireplica up --build -d
docker compose --profile seed run --rm seed
backend/venv/Scripts/python backend/scripts/verificar_socketio_multireplica.py
```

`REDIS_URL` activa automáticamente la cola compartida. Sin esa variable,
Socket.IO conserva el manager local, que es el comportamiento intencional de
pytest y de un entorno de desarrollo mínimo sin Redis.
