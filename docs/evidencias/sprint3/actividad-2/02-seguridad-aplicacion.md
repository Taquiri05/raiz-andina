# Sprint 3 · Actividad 2.2 · Seguridad de la aplicación

**29 de noviembre de 2026 · Lima**

Repositorio `raiz-andina-ordenado` · rama `sprint3/despliegue`

## Protecciones y verificación

| Protección | Implementación y comprobación |
| --- | --- |
| Claves de producción | `SECRET_KEY` y `JWT_SECRET_KEY` deben ser distintas y tener al menos 32 bytes UTF-8. El arranque rechaza marcadores, valores de ejemplo conocidos y patrones repetidos. El error solo identifica la variable y el requisito. Las claves de prueba versionadas tienen longitud suficiente y se rechazan en producción. |
| CORS HTTP y Socket.IO | Flask y Socket.IO comparten la lista de orígenes. Las pruebas verifican el preflight con Bearer, la aceptación de orígenes legítimos, incluido IPv6, y el rechazo de subdominios ajenos, HTTP y el origen `null`. |
| Renovación y revocación | Redis comprueba el JTI y la marca de cierre por cuenta. Si la comprobación del refresh falla, la API devuelve `503` sin emitir un token. Se probaron error de conexión, circuito abierto, marca ilegible y recuperación. Un refresh revocado sigue recibiendo `401` con Redis operativo. El logout solo procesa el refresh adjunto cuando pertenece a la misma cuenta. |
| Rutas y rate limiting | `/api/dev` queda fuera del mapa de producción y devuelve `404`. Producción mantiene Flask-Limiter activo y valida que los límites sean positivos. El login conserva el umbral predeterminado de cinco intentos por minuto y el respaldo en memoria por proceso. Las pruebas verifican `429` ante Redis caído y cabeceras de proxy sin confianza. `X-Forwarded-For` se ignora y `CF-Connecting-IP` solo se usa cuando el par está configurado como confiable. |
| Respuestas y logs | Las respuestas de autenticación indican `Cache-Control: no-store`. Los errores JWT devuelven mensajes genéricos. En producción Flask conserva el tipo de excepción en su log, sin copiar mensajes, traza ni URL de la petición. SQLAlchemy oculta los parámetros de consultas en sus diagnósticos. |

## Resultados

| Corrida | Aprobadas | Fallidas | Omitidas | Duración |
| --- | ---: | ---: | ---: | ---: |
| Regresión final del backend | 766 | 0 | 0 | 122,20 s |

Se ejecutaron pruebas de seguridad, autenticación, configuración, Redis degradado, recuperación, cuentas, comprobantes, Socket.IO, Swagger, rutas de desarrollo y arquitectura. Se usaron SQLite en memoria, Redis simulado y configuración ficticia con la carga local de dotenv deshabilitada en pytest. La corrida final trató cualquier advertencia de longitud de clave de PyJWT como error. Registró cero advertencias de PyJWT y 16 advertencias preexistentes por el uso de `Query.get()` en pruebas de SQLAlchemy.

Las cuatro fallas del primer lote se corrigieron al obtener tokens mediante el login de prueba y evitar instancias ORM desprendidas de su sesión. La primera regresión ampliada detectó que faltaba el ejemplo del `503` en OpenAPI. Se completó el contrato antes de la corrida final. `git diff --check` terminó sin errores.

## Política de acceso y riesgos pendientes

- Cuando Redis falla, los access tokens firmados y vigentes conservan el acceso HTTP y pueden autenticar conexiones nuevas hasta expirar, con una vida de 15 minutos. La conexión Socket.IO guarda el contexto al iniciar. Queda pendiente revalidar o desconectar sesiones ya abiertas cuando el JWT expire o se revoque.
- Durante la caída se bloquea el refresh. Un logout o cambio de contraseña que no pudo registrar su revocación todavía puede dejar un refresh utilizable cuando Redis vuelva, si sigue vigente y la cuenta está activa. Queda pendiente un registro duradero de revocaciones o una política de confirmación. El respaldo de Flask-Limiter durante la caída se aplica por proceso.
- El frontend conserva los tokens Bearer en `localStorage`. Un XSS en el mismo origen puede leer el access y el refresh. Queda pendiente la transición de almacenamiento y la protección asociada; este paso preserva el mecanismo Bearer.
- Queda pendiente verificar la redacción de datos en los logs del proxy, los logs explícitos de integraciones y la telemetría externa. La protección de Flask cubre sus excepciones no controladas en producción.
- Se verificaron los perfiles locales mediante pruebas. La configuración real de claves, orígenes y proxies en preproducción se validará en el despliegue.

## Archivos del paso

- Backend y plantilla: `backend/config.py`, `backend/.env.example`, `backend/app/__init__.py`, `backend/app/extensions.py`, `backend/app/core/infrastructure/config_obligatoria.py` y `backend/app/modules/autenticacion/presentation/routes.py`.
- Contrato y pruebas: `backend/docs/openapi/auth/refresh.yml`, `.github/workflows/ci.yml`, `backend/tests/config_produccion.py`, `backend/tests/unit/test_config_obligatoria.py` y las pruebas de integración `test_auth_routes.py`, `test_redis_degradado.py`, `test_rate_limiting.py` y `test_seguridad_produccion.py`.
- Documentación: `.kiro/specs/architecture.md`, `.kiro/specs/quality-scenarios.md`, `docs/despliegue.md`, `docs/seguridad-resultados.md` y esta evidencia.
