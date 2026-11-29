# Resultados de las pruebas de seguridad

Fecha de la corrida: 15/11/2026 (cierre de Fase 3, sub-bloque B4). Todas las pruebas se ejecutaron con
`pytest` sobre SQLite en memoria y Redis simulado: no tocan MySQL, `backend/.env`, `raiz_andina_dev` ni ningún servicio
externo. Los datos y credenciales de las pruebas son ficticios.

## Resumen

| Área | Archivos de prueba | Resultado |
| --- | --- | --- |
| Autenticación y sesión | `test_auth_routes`, `test_recuperar_password`, `test_usuarios_routes`, `test_auth_service`, `test_autenticacion_application`, `test_redis_degradado` | **83 pasaron** |
| Roles (RBAC) | `test_rbac_sede`, `test_cuentas_mozo`, `test_cocina_routes`, `test_parametros_routes`, `test_sede_routes` | **55 pasaron** |
| Limitador de peticiones | `test_rate_limiting` (y los 429 de `test_recuperar_password`, ya contados arriba) | **5 pasaron** |
| Inyección y entradas hostiles | `test_seguridad_inyeccion` (nuevo en este sub-bloque) | **22 pasaron** |
| Aislamiento entre sedes (IDOR) | `test_aislamiento_reservas_sede`, `test_seguimiento_autorizacion`, `test_alertas_demora_routes`, `test_inventario_routes`, `test_reportes_endpoint`, `test_atencion_mesa`, `test_cancelacion_cliente` | **64 pasaron** |
| Pagos: firma de webhook, reembolsos y comprobante | `test_pago_routes`, `test_reembolso`, `test_comprobante` | **69 pasaron** |
| Configuración, secretos y entorno | `test_config_obligatoria`, `test_preparacion_produccion`, `test_dev_routes`, `test_base_alterna` | **70 pasaron** |
| Arquitectura (dependencias entre capas) | `tests/architecture` | **3 pasaron** |

Un archivo puede contar en más de un área si ejercita varias; la tabla no se suma. Suite completa tras este
sub-bloque: ver el informe del cierre (sin fallas).

## 1. Autenticación

| Control | Evidencia |
| --- | --- |
| Credenciales inválidas, correo inexistente y cuenta inactiva se rechazan (401) sin distinguir el motivo. | `test_auth_routes::TestLoginEndpoint` |
| Access token de 15 min y refresh de 7 días; un access token no sirve como refresh. | `test_auth_routes::TestRefreshEndpoint` |
| Logout y refresh revocan el token: el token revocado deja de servir. | `test_auth_routes` (`test_token_revocado_no_sirve_tras_logout`, `test_refresh_con_token_revocado_falla`) |
| Contraseñas con hash (bcrypt) y política mínima de longitud; cambio de contraseña exige la actual. | `test_auth_routes::TestCambiarPasswordEndpoint`, `test_auth_service` |
| Recuperación de contraseña: token de un solo uso, caduca a los 30 min, se guarda solo su hash, un pedido nuevo invalida el anterior, y la respuesta es idéntica para correos registrados y no registrados (sin enumeración, ni por latencia: el correo SMTP real sale en un hilo aparte). | `test_recuperar_password`, `test_preparacion_produccion` |
| Si Redis cae, los access tokens vigentes y el cierre local de sesión siguen operando. La renovación devuelve 503 sin emitir un token. | `test_redis_degradado` |
| Variables obligatorias en producción (`SECRET_KEY`, `JWT_SECRET_KEY`, `DATABASE_URL`, SMTP si se usa) y sin claves por defecto; el mensaje de error nunca incluye valores. | `test_config_obligatoria`, `test_preparacion_produccion` |

## 2. Roles y permisos

| Control | Evidencia |
| --- | --- |
| ADMIN_SEDE y COCINA no pueden listar, crear, ver, editar ni desactivar cuentas; solo SUPER_ADMIN. | `test_rbac_sede::TestGestionCuentasSoloSuperAdmin` |
| Un mozo solo se crea con sede y solo SUPER_ADMIN crea mozos; un mozo desactivado no inicia sesión. | `test_cuentas_mozo` |
| COCINA solo ve el tablero de su sede, sin precios. | `test_cocina_routes` |
| El mozo ve el comprobante únicamente de pedidos de mesa de su sede. | `test_atencion_mesa::test_comprobante_del_cobro_presencial...` |
| Playwright (última corrida completa: 161 pasaron, dos veces seguidas): un ADMIN_SEDE o COCINA que abre `/super-admin` por URL es devuelto; ADMIN_SEDE recibe 403 en la API de parámetros y no ve la pestaña. | `paso14-super-admin`, `paso15-recuperacion-parametros` |

## 3. Limitador de peticiones

| Control | Evidencia |
| --- | --- |
| Login: el 6.º intento en un minuto responde 429, incluso con credenciales correctas (ESC-10). | `test_rate_limiting::TestRateLimitLogin` |
| Recuperación de contraseña: el 4.º pedido en un minuto responde 429, también para correos no registrados. | `test_recuperar_password` |
| Detrás de Cloudflare el límite es por la IP real (`CF-Connecting-IP`) **solo** si el origen está en `TRUSTED_PROXY_CIDRS`; una cabecera falsificada desde otro origen no reparte el contador. La auditoría registra la misma IP real. | `test_rate_limiting`, `test_preparacion_produccion` |
| Si falla el almacén compartido (Redis), el login conserva su límite local por proceso. | `test_redis_degradado::test_login_usa_limite_local...` |

## 4. Inyección y entradas hostiles (nuevo)

Antes de este sub-bloque no había pruebas específicas de inyección. `test_seguridad_inyeccion.py` aplica seis cargas SQL
típicas (`' OR '1'='1' --`, `'; DROP TABLE ...`, `UNION SELECT ...`, comodines `%`, comillas dobles) a login,
consultas públicas (seguimiento por código, reservas por código, categorías y platillos) y filtros administrativos
(pedidos, alertas, cuentas, reservas, historial, auditoría, inventario) y comprueba que: ninguna respuesta es un 500, el
login nunca se salta, no se crean ni se pierden filas y no se filtran datos (`password_hash`, correos). También comprueba
que un nombre con `<script>` se devuelve como JSON y que cuerpos con tipos inesperados no provocan errores internos.

Hallazgo corregido: una fecha mal escrita en los filtros (`?fecha_desde=ayer`) provocaba un **500** en
`GET /api/admin/pedidos`, `/api/admin/takeaway/historial`, `/api/admin/reservas/historial`, `GET /api/reservas` y
`GET /api/takeaway`. Ahora responden 422 con `{"error": "La fecha debe tener el formato AAAA-MM-DD.", "codigo": "FECHA_INVALIDA"}`.
No había riesgo de inyección (la fecha se interpretaba con `date.fromisoformat`), pero sí un error interno visible.

Por diseño: todas las consultas usan SQLAlchemy con parámetros (no se arma SQL con texto del usuario) y las entradas
JSON se validan con esquemas de Marshmallow. El frontend es React, que escapa el texto al renderizar.

## 5. Aislamiento entre sedes (IDOR)

| Control | Evidencia |
| --- | --- |
| ADMIN_SEDE de la sede 1 no puede editar, desactivar, marcar agotado ni subir imagen de un producto de la sede 2; SUPER_ADMIN sí. | `test_rbac_sede::TestAislamientoProductosPorSede` |
| No puede cambiar el estado de un pedido de otra sede ni verlo en el panel. | `test_rbac_sede::TestAislamientoPedidosPorSede` |
| Mesas y reservas: solo lista y opera las de su sede (404 uniforme para las ajenas). | `test_aislamiento_reservas_sede` |
| Seguimiento de pedidos: el invitado necesita su token (solo se guarda su hash); un cliente solo ve sus pedidos; el pedido ajeno devuelve el mismo 404 que uno inexistente. | `test_seguimiento_autorizacion` |
| Alertas de demora, inventario, reportes y cuentas de mesa: el alcance sale del JWT, nunca del cuerpo ni de la URL; pedir otra sede da 404. | `test_alertas_demora_routes`, `test_inventario_routes`, `test_reportes_endpoint`, `test_atencion_mesa` |
| Comprobante: 404 uniforme para pedidos ajenos, de otra sede, de cocina y anónimos; el mozo no ve pedidos que no son de mesa. | `test_comprobante`, `test_atencion_mesa` |
| Playwright: un ADMIN_SEDE no ve productos ni pedidos de la sede 2. | `paso13-admin-sede` (caso 6) |

## 6. Pagos y secretos

- La firma `x-signature` del webhook de Mercado Pago se valida; sin firma válida, 401 y sin consultar la API. Webhook
  duplicado: 200 sin reprocesar (`test_pago_routes`).
- Reembolsos: orden de bloqueos pago → pedido, monto igual al pagado, rechazos de la pasarela sin cambios
  (`test_reembolso`).
- Las rutas `/api/dev/*` y el campo `database` de `/api/health` no existen en producción (`test_dev_routes`); la base
  alterna E2E solo se acepta en desarrollo y con lista cerrada (`test_base_alterna`).
- Los seeds no crean usuarios de demostración en producción (`test_preparacion_produccion`).

## 7. Hallazgos históricos y estado del Sprint 3

Las verificaciones vigentes de dependencias, privacidad, integración externa y protección E2E se registran en la evidencia de la Actividad 2. Las cifras de noviembre que siguen corresponden al diagnóstico histórico. [Auditorías de dependencias](evidencias/sprint3/actividad-2/04-dependencias-vulnerabilidades.md) · [Validación final](evidencias/sprint3/actividad-2/08-validacion-final.md)

1. **Dependencias del frontend.** `npm audit --omit=dev` (15/11/2026) informa 5 vulnerabilidades en dependencias de
   ejecución: `axios` (alta; rango 1.0.0 – 1.19.0 con prototype pollution, ReDoS y problemas de proxy/HTTP2 en el
   adaptador), `follow-redirects` (alta), `zod` (alta; la corrección es de versión mayor), `react-router` y
   `react-router-dom` (moderadas). Todas tienen versión corregida disponible. No se actualizaron: cambiar dependencias
   requiere aprobación. Recomendación: subir `axios`, `follow-redirects` y `react-router(-dom)` (cambios de rango menor) y
   evaluar `zod` 4 aparte.
2. **Dependencias de Python.** No hay `pip-audit` instalado (dependencia nueva); sin auditoría automática del backend.
3. **No hay pruebas dinámicas de seguridad** (escaneo con OWASP ZAP u otro) ni revisión de cabeceras HTTP de seguridad;
   las reglas de Cloudflare/WAF se definen en el despliegue (`docs/despliegue.md`).
4. **Actualizado tras las decisiones:** `axios` y `follow-redirects` ya están corregidos; quedan `react-router(-dom)` y `zod`, cuya corrección exige un salto mayor (7.x y 4.x) y no se aplicó. Reservas ya responde 409 `SEDE_INACTIVA`; `sentry-sdk` está aprobado y agregado.
