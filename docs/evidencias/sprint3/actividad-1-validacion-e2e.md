# Sprint 3 · Actividad 1 · Actualización de dependencias y validación local

**29 de noviembre de 2026 · Lima**
Repositorio `raiz-andina-ordenado` · rama `sprint3/despliegue`

## Resultados

| Corrida | Inicio en Lima | Seleccionadas | Aprobadas | Fallidas | Omitidas | Duración |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Prioritaria | 03:04:49 | 72 | 72 | 0 | 0 | 3 min 47,034 s |
| Completa sin `@mp` | 03:08:48 | 172 | 171 | 0 | 1 | 6 min 23,805 s |

Las duraciones y los conteos proceden del reporte JSON de Playwright. Ambas corridas terminaron con código 0, sin reintentos ni casos intermitentes. La corrida prioritaria incluyó autenticación, navegación, accesibilidad, atención de mesas, pedidos, carrito, reservas y formularios. Se ejecutaron 64 casos de Chromium y 8 de móvil a 360 px. La suite completa seleccionó 164 casos de Chromium y 8 de móvil a 360 px.

El filtro `--grep-invert '@mp'` excluyó tres casos de integración externa de Mercado Pago. Playwright omitió un caso seleccionado de `paso13-admin-sede.spec.js:41`, «crear un producto nuevo con imagen lo agrega a la lista». Se aplicó la guarda existente de Cloudinary para prescindir de una cuenta externa durante la corrida. Los tres casos filtrados quedan fuera de la columna «Omitidas».

## Evidencia de aislamiento

- El entorno previo quedó preparado con Python 3.13.1 y `backend/venv`. Se instalaron las dependencias de `backend/requirements.txt` y `pip check` pasó. Se usaron Node 24.11.1, Playwright 1.63.0 y Chromium 153.0.8010.12.
- La primera revisión quedó bloqueada por falta de una conexión local de desarrollo. El `.env` raíz declara `DATABASE_URL`, que corresponde a producción. La configuración local de `DATABASE_URL_DEV` se resolvió fuera de esta corrida. El `backend/.env` está ignorado por Git. Los archivos de entorno se usaron mediante el arranque normal de la aplicación.
- Antes de cada reinicio, SQLAlchemy confirmó una conexión MySQL local, `SELECT DATABASE()` devolvió exactamente `raiz_andina_e2e` y `SHOW GRANTS FOR CURRENT_USER()` confirmó permisos limitados a esa base. Solo se registraron los resultados de esas comprobaciones.
- Un backend temporal de solo verificación respondió HTTP 200 en `GET /api/health` con `status=ok` y `database=raiz_andina_e2e` en ambos intentos. Se cerró antes de arrancar los servidores de Playwright. El `global-setup` volvió a confirmar la base tras el arranque de cada corrida.
- Se mantuvo `PW_E2E_DB=1` con `DB_NAME_OVERRIDE=raiz_andina_e2e`. El reinicio existente aplicó sus guardas y operó sobre las tablas de esa base. La configuración temporal usó Redis simulado, correo local en archivos y límites de login y recuperación ampliados a 2000 por minuto para la corrida. Los E2E se ejecutaron con un worker. La base de desarrollo y los servicios de Willakuy quedaron fuera de la ejecución.

## Compatibilidad y artefactos

El recorrido del mozo pasó desde la apertura de cuenta hasta el cobro, incluyendo los avisos de cocina, la separación entre sedes, la accesibilidad y el ancho de 360 px. También aprobaron las rutas por rol, la persistencia de sesión y los formularios de autenticación, pedidos y reservas. Los resultados no requirieron correcciones adicionales de React Router 7, Zod 4 ni del panel del mozo.

- Reporte HTML prioritario en `frontend/playwright-report/sprint3-prioritarias-20261129T080449/index.html`.
- Reporte HTML completo en `frontend/playwright-report/sprint3-completa-20261129T080847/index.html`.
- Los reportes, los artefactos de prueba y el entorno virtual están excluidos de Git. Los reportes HTML permanecen en la copia de trabajo local.

## Cierre de la actividad

Las únicas dependencias directas actualizadas fueron `react-router-dom` 7.18.7 y `zod` 4.6.7. El cierre incluye los ajustes de compatibilidad de los formularios y la configuración de Jest. Las pruebas del adaptador cubren los mensajes por campo y la normalización de datos.

| Verificación | Resultado |
| --- | --- |
| `npm test -- --runInBand` | 190 aprobadas, 20 suites aprobadas, 0 fallidas y 0 omitidas. Duración de 6,97 s. |
| `npm run test:coverage` | 190 aprobadas en 20 suites. Cobertura de líneas del 24,00 %. Duración de 16,25 s. |
| `npm run build` | Compilación exitosa en 7,12 s. Vite y Rollup emitieron advertencias de empaquetado. |
| `npm audit --omit=dev` | 0 vulnerabilidades reportadas en dependencias de producción. Código de salida 0. |
| `npm audit` | 17 alertas al incluir desarrollo. Doce moderadas, cinco altas y cero críticas. Código de salida 1. |

### Observaciones de seguridad pendientes

- La auditoría completa registró alertas altas para `browserslist`, `nanoid`, `postcss`, `source-map-js` y `vite`. Queda pendiente evaluar y validar sus actualizaciones en la cadena de desarrollo. El resultado de npm cubre dependencias de JavaScript y no constituye una auditoría del backend.
- Durante los E2E, PyJWT advirtió que la clave HMAC efectiva del entorno local era menor al mínimo recomendado para HS256. Queda pendiente verificar la longitud de las claves de JWT en los entornos de despliegue y rotar las que estén por debajo del mínimo.
- Queda pendiente verificar la subida real a Cloudinary en una cuenta de pruebas aislada y los tres escenarios `@mp` en el entorno de pruebas de Mercado Pago. Los flujos de pago simulados incluidos en la suite sí se ejecutaron.
