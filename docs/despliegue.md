# Despliegue a producción (Fase 4)

Lista de comprobación para publicar Raíz Andina. **No contiene IDs, contraseñas, claves ni RUC**: donde hace falta un
valor se nombra la variable y se indica dónde guardarla. Las pruebas y las capturas del proyecto nunca usan estos
entornos; `raiz_andina_dev` y `raiz_andina_e2e` son bases locales y no se despliegan.

```
Usuario ─► Cloudflare (DNS, TLS, WAF) ─┬─► Vercel ........... frontend (React/Vite)
                                       └─► Azure Container Apps
                                            ├─ web ......... Gunicorn gthread + Flask-SocketIO (API y tiempo real)
                                            ├─ worker ...... scheduler + RQ (correos, conciliación, jobs periódicos)
                                            └─ job migración  flask db upgrade
                                                 │
                                   Azure Database for MySQL      Upstash Redis (TLS)
```

Servicios de apoyo ya integrados en el código: Mercado Pago (pagos y reembolsos), Cloudinary (fotos), SMTP (correo) y
Sentry (opcional). Los workflows están en `.github/workflows/`: `ci.yml` (pruebas) y `cd.yml` (despliegue **manual**).

## 1. Antes de empezar

- [ ] CI verde en Linux (`ci.yml`: pytest, build y Playwright sin `@mp`) sobre el commit que se va a publicar.
- [ ] Dominio propio en Cloudflare y, para el correo, un proveedor SMTP (con SPF/DKIM del dominio remitente).
- [ ] Cuentas de producción de Mercado Pago, Cloudinary y (opcional) Sentry. **Nunca** reutilices claves de pruebas.
- [ ] `docs/seguridad-resultados.md` revisado y sin hallazgos abiertos.

## 2. Variables de entorno de la API (web, worker y job de migración)

Se guardan como **secretos de Azure Container Apps** (o Key Vault referenciado desde ACA), nunca en GitHub ni en el
repositorio. Las plantillas con marcadores están en `backend/.env.example` y `.env.example`.

| Variable | Obligatoria | Notas |
| --- | --- | --- |
| `FLASK_ENV` | sí | `production`. Desactiva `/api/dev`, el seed demo y el modo depuración. |
| `DATABASE_URL` | sí | MySQL de Azure, usuario de aplicación con privilegios mínimos, `mysql+pymysql://...`. |
| `SECRET_KEY`, `JWT_SECRET_KEY` | sí | Distintas entre sí, aleatorias (`python -c "import secrets; print(secrets.token_hex(32))"`). Sin ellas la app no arranca. |
| `REDIS_URL` | sí | Upstash con TLS (`rediss://...`). Alimenta Socket.IO, RQ, la lista de revocación JWT y el limitador. Mismo valor en web y worker. |
| `SOCKETIO_REDIS_CHANNEL` | no | Mismo valor en todas las réplicas (por defecto `raiz_andina_socketio`). |
| `CORS_ORIGINS`, `FRONTEND_URL` | sí | URL pública del frontend (Vercel/dominio), sin `localhost`. |
| `MAIL_BACKEND` | sí | `smtp` (por defecto en producción). Con `smtp` la app **no arranca** sin `MAIL_SMTP_HOST`. |
| `MAIL_SMTP_HOST`, `MAIL_SMTP_PORT`, `MAIL_SMTP_TLS` | con `smtp` | Puerto 587 con TLS es lo habitual. |
| `MAIL_SMTP_USER`, `MAIL_SMTP_PASSWORD` | si el proveedor las pide | Si defines el usuario, la clave es obligatoria. |
| `MAIL_FROM` | recomendada | `Raíz Andina <no-responder@tu-dominio>`; debe coincidir con el dominio autenticado en el proveedor. |
| `MP_ACCESS_TOKEN`, `MP_WEBHOOK_SECRET`, `MP_PUBLIC_KEY` | sí | Credenciales de **producción**. El token privado nunca llega al frontend. |
| `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET` | sí | Fotos de producto. |
| `TRUSTED_PROXY_CIDRS` | sí tras Cloudflare | Ver el apartado 6. Vacío = se ignora `CF-Connecting-IP`. |
| `RATELIMIT_LOGIN`, `RATELIMIT_RECUPERAR`, `RATELIMIT_RESERVA_ACCESO`, `RATELIMIT_LISTA_ESPERA` | no | Los valores por defecto son los de producción; no los subas. |
| `SENTRY_DSN`, `SENTRY_TRACES_SAMPLE_RATE`, `SENTRY_RELEASE` | no | Ver el apartado 8. |
| `SEED_SUPERADMIN_EMAIL`, `SEED_SUPERADMIN_PASSWORD` | solo el primer día | Ver el apartado 7. Quítalas después. |

**No definir nunca en producción:** `PERMITIR_SEED_DEMO`, `USE_FAKE_REDIS`, `DB_NAME_OVERRIDE`, `DATABASE_URL_DEV`.

## 3. Azure Container Registry y Azure Container Apps

1. Crear un Azure Container Registry y un entorno de Container Apps en la misma región que MySQL.
2. Crear **tres** recursos con la **misma imagen** del backend (`backend/Dockerfile`):
   - `web`: comando por defecto (Gunicorn `gthread`, 1 worker, 8 hilos), puerto 5000, ingreso externo,
     sondeo `GET /api/health`. Escalado horizontal por réplicas (Redis es el bus de Socket.IO) y **afinidad de sesión**
     activada: Socket.IO usa WebSocket y un cliente debe volver a la misma réplica durante su sesión.
   - `worker`: comando `sh -c "python scheduler.py && exec python worker.py"`, **sin ingreso** y con **una sola réplica**
     (mínimo = máximo = 1) para que los jobs periódicos no se dupliquen. Envía los correos de comprobante y reembolso.
   - job de migración (manual): comando `flask --app run:app db upgrade`. Es la **única** vía para cambiar el esquema;
     web y worker nunca migran.
3. Cargar las variables del apartado 2 como secretos y referenciarlas en los tres recursos.
4. Ejecutar el workflow `cd.yml` desde la pestaña Actions → *Run workflow* (elige `staging` o `production`). Construye la
   imagen en el registro, ejecuta el job de migración, actualiza `web` y `worker` y comprueba `/api/health`.
   - En GitHub, el *environment* correspondiente necesita los secretos `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`,
     `AZURE_SUBSCRIPTION_ID` (federación OIDC, sin contraseña) y las variables `ACR_NAME`, `AZURE_RESOURCE_GROUP`,
     `ACA_WEB_NAME`, `ACA_WORKER_NAME`, `ACA_MIGRATE_JOB` y `API_BASE_URL`. Activa la aprobación obligatoria en
     `production`.

## 4. Azure Database for MySQL

- MySQL 8, red privada (o reglas de firewall solo para Container Apps), `utf8mb4`, copias de seguridad automáticas con
  retención acordada y TLS obligatorio.
- Usuario de aplicación con privilegios solo sobre su base (no el administrador del servidor).
- Esquema **solo** por el job de migración. Antes de cada migración que altere datos, tomar una copia o punto de
  restauración. Las migraciones son aditivas y traen `downgrade` (ver `backend/migrations`).

## 5. Upstash Redis

- Una base con TLS; copiar la URL `rediss://` a `REDIS_URL` en web y worker.
- Mismo `SOCKETIO_REDIS_CHANNEL` en todas las réplicas. Redis no es fuente de verdad: si cae, el sistema degrada (los JWT
  revocados se aceptan hasta que expiren, 15 min; el limitador usa memoria por proceso; el correo se reintenta).

## 6. Cloudflare y la IP real del cliente

1. Apuntar el dominio de la API a Container Apps y el del frontend a Vercel, con proxy activado y TLS en modo *Full
   (strict)*.
2. WAF y límites de Cloudflare delante de la API. **Excluir** `POST /api/webhooks/mercadopago` de los desafíos
   (*managed challenge*/JS): Mercado Pago no resuelve desafíos. La firma `x-signature` se valida en la aplicación.
3. `TRUSTED_PROXY_CIDRS`: lista separada por comas de CIDR/IP **del punto que se conecta directamente a la aplicación**
   (el valor que ve Flask como `request.remote_addr`), no de los clientes. Solo si ese origen coincide, la app toma la IP
   real de `CF-Connecting-IP`; con cualquier otro origen la cabecera se ignora (no se puede falsificar).
   - Si el tráfico llega a Flask directo desde Cloudflare, usa los rangos publicados en
     <https://www.cloudflare.com/ips/>.
   - En Azure Container Apps el ingreso (Envoy) termina la conexión y es el origen directo: usa el rango interno de ese
     ingreso. Compruébalo en un entorno de pruebas (los registros de auditoría guardan la IP resuelta) y, mientras no
     estés seguro, déjala vacía: la app limitará por la IP del ingreso, que es seguro pero compartido.
   - Una entrada inválida impide arrancar la aplicación (mensaje claro, sin valores).
   - **Pendiente de despliegue: verificar en preproducción** qué IP ve Flask como origen directo detrás de Azure Container Apps y Cloudflare, y fijar `TRUSTED_PROXY_CIDRS` con ese rango antes de producción.
4. La IP resuelta se usa para el límite de peticiones (Flask-Limiter) y para el registro de auditoría.

## 7. Datos iniciales (seed) y primer administrador

- En `FLASK_ENV=production`, `python seed.py` carga solo datos base (sedes, categorías, parámetros, cupones, mesas y
  carta de ejemplo) y **no crea** el superadministrador, administradores de sede, cocina ni mozos de demostración
  (sus contraseñas están en el código fuente).
- Primer acceso: define `SEED_SUPERADMIN_EMAIL` y `SEED_SUPERADMIN_PASSWORD` en el job de migración/seed, ejecuta
  `python seed.py` una vez, **cambia la contraseña desde la aplicación** y elimina ambas variables. La contraseña no se
  imprime en ningún log. El resto de cuentas se crea desde el panel de Super Admin.
- Las sedes, mesas y la carta de ejemplo **sí se cargan** en producción (el sistema las necesita para operar); se editan después desde el panel. Sustituir en el panel de Super Admin los datos de ejemplo (nombres y direcciones de sede, productos, mesas) por los
  reales.

## 8. Sentry (opcional)

- Se activa **solo** si `SENTRY_DSN` tiene valor y el paquete `sentry-sdk` está instalado en la imagen. Sin DSN no se
  importa ni se envía nada. Se inicializa sin datos personales (`send_default_pii=False`).
- `sentry-sdk` (MIT, aprobado) está en `backend/requirements.txt`, pero sigue siendo opcional: sin `SENTRY_DSN` no se
  importa ni se envía nada.

## 9. Frontend en Vercel

- Proyecto conectado al repositorio (carpeta `frontend`, `npm run build`, salida `dist`). `vercel.json` ya reescribe las
  rutas a `index.html`.
- Variables de compilación: `VITE_API_URL` (URL pública de la API terminada en `/api`) y `VITE_MP_PUBLIC_KEY` (la clave
  **pública** de producción). Nunca incluir claves privadas en el bundle.
- `VITE_MP_MODO_PRUEBA` (opcional): `true` activa el modo prueba de pagos (franja «Modo prueba: los pagos son simulados», botón
  «Rellenar datos de prueba» y celulares de prueba de Mercado Pago en Yape). Si no se define vale `true` en desarrollo y `false`
  en producción; en Vercel déjala sin definir o en `false`. Con `false` la validación de Yape es estricta (celular peruano de 9
  dígitos que empieza con 9 y OTP de 6 dígitos).
- Alternativa autoalojada: `frontend/Dockerfile` (Nginx con reescritura a `index.html`).

## 10. Verificación posterior al despliegue

- [ ] `GET /api/health` responde 200 (lo hace el workflow).
- [ ] Login con el superadministrador inicial; `POST /api/auth/recuperar` entrega un correo real.
- [ ] Una migración aplicada (`flask db current` en el job) y `web` + `worker` sobre la misma imagen.
- [ ] Socket.IO: el tablero de cocina recibe un pedido nuevo con dos réplicas de `web`.
- [ ] Un pago de bajo monto confirma por webhook; se recibe el comprobante; un reembolso de prueba envía su correo.
- [ ] La URL del webhook de Mercado Pago apunta a `/api/webhooks/mercadopago` y `MP_WEBHOOK_SECRET` está definido: **en producción el webhook es el camino principal** para confirmar pagos. La conciliación bajo demanda del seguimiento (ver «Conciliación de pagos») es solo un respaldo.
- [ ] `/api/dev/*` responde 404 y `GET /api/health` no expone el nombre de la base.
- [ ] Cabeceras: la IP en auditoría es la del cliente, no la del proxy.

## 11. Reversión

Volver a la revisión anterior de `web` y `worker` desde Container Apps. Si hubo migración, aplicar su `downgrade` solo
tras revisar que no destruye datos y con copia previa. Documentar el incidente en `docs/`.

## Conciliación de pagos (respaldo del webhook)

- **Camino principal:** el webhook de Mercado Pago (`POST /api/webhooks/mercadopago`, firma `x-signature`). Es el que debe confirmar los pagos en producción.
- **Respaldo 1:** el job periódico de conciliación (RF-PAG-04) revisa los intentos pendientes de más de 5 minutos.
- **Respaldo 2 (bajo demanda):** `GET /api/pedidos/estado/:codigo` con el pago pendiente consulta a Mercado Pago por el `payment_id` del intento y aplica la misma confirmación que el webhook. Máximo una consulta cada 5 s por pedido (clave en Redis); si Mercado Pago no responde, el pedido sigue pendiente sin error visible. Sirve en local, donde el webhook no llega. No requiere variables nuevas.
