# Sprint 3 · Actividad 2.8 · Validación final

**29 de noviembre de 2026 · Lima**

El cierre continuó con las dependencias expresamente autorizadas. Se verificaron las auditorías, ambas imágenes ajustadas y su ejecución en una red interna con TLS. El propietario corrigió el permiso local de MySQL y el nuevo preflight aprobó. Flask-SocketIO 5.6.1 corrigió el fallo de eventos. Se completó el cierre técnico local tras aprobar la regresión final de pytest y Playwright y escanear la imagen backend reconstruida.

## Pruebas

| Corrida | Ejecutadas | Aprobadas | Fallidas | Omitidas | Duración | Cobertura |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Pytest final, Flask-SocketIO 5.6.1 | 2412 | 2412 | 0 | 0 | 567,71 s | Regresión sin instrumentación de cobertura |
| Pytest histórico, Flask 3.1.3 y Flask-SocketIO 5.4.1 | 2412 | 2373 | 39 | 0 | 781,71 s | Líneas 94,33 %, ramas 86,91 %, provisional |
| Pytest completo, antes de actualizar dependencias | 2412 | 2412 | 0 | 0 | 567,40 s | Medición separada |
| Pytest completo, medición con cobertura | 2411 | 2409 | 2 | 0 | 878,94 s | Líneas 95,64 %, ramas 89,14 % |
| Pytest dirigido, arquitectura, TLS, guards E2E, scheduler, salud y Swagger | 501 | 501 | 0 | 0 | 66,12 s | — |
| Pytest dirigido después del ajuste de TLS y dotenv | 34 | 34 | 0 | 0 | 1,75 s | — |
| Jest completo con lockfile reinstalado, 20 suites | 190 | 190 | 0 | 0 | 30,698 s | Líneas 24,00 %, ramas 23,11 % |
| Playwright dirigido con Flask-SocketIO 5.6.1 | 12 | 12 | 0 | 0 | 63,25 s | Los 12 escenarios antes fallidos |
| Playwright final sin `@mp`, con 5.6.1 | 172 seleccionados | 171 | 0 | 1 | 383,75 s | Omitida la subida a Cloudinary |
| Playwright histórico sin `@mp`, con 5.4.1 | 172 seleccionados | 159 | 12 | 1 | 303,64 s en la continuación | Dos tramos sin repetir casos terminados |
| Pytest dirigido con Flask-SocketIO 5.6.1 | 39 | 39 | 0 | 0 | 17,17 s | Los 39 casos antes fallidos |

La primera corrida completa con cobertura registró 2404 aprobadas y dos fallidas en 905,28 s. Una detectó que la presentación de salud importaba infraestructura directamente. Se corrigió inyectando el puerto desde la raíz de composición. La otra detectó que la prueba de dotenv podía buscar un archivo de entorno por encima de su directorio temporal. Se aisló la búsqueda con un archivo vacío de la propia prueba y se volvió a ejecutar esa prueba con éxito.

La segunda corrida con cobertura registró 2409 aprobadas y dos fallidas en 878,94 s. Pasó arquitectura y todavía usó la prueba de dotenv anterior al ajuste. En el rechazo de una CA incorrecta, Windows cerró el extremo servidor de la conexión con un reset. La prueba conserva la exigencia de `SSLCertVerificationError` en el cliente y acepta ese cierre del servidor solo en los casos de rechazo.

La última corrida completa, sin instrumentación de cobertura, aprobó las 2412 pruebas. La regresión separada de 34 pruebas confirmó la corrección final de TLS y dotenv.

La segunda medición fue de 95,64 % de líneas (12 229 de 12 786) y 89,14 % de ramas (2323 de 2606). El reporte de cobertura corresponde a esa corrida. El 94,96 % de líneas de la referencia histórica corresponde al informe exitoso del 24/11/2026. La medición provisional de 95,55 % del 26/11/2026 registraba errores de ejecución. Comparar líneas con líneas. La cobertura Jest coincide con la línea base de la Actividad 1.

Los 39 fallos con el árbol actualizado ocurrieron en pruebas de eventos Socket.IO. Flask-SocketIO 5.4.1 intenta asignar la sesión de Flask 3.1.3 sin un setter. Flask-SocketIO 5.6.1 contiene la corrección oficial y se instaló después de recibir autorización. Ambas compilaciones Vite aprobaron tras `npm ci`. Trivy escaneó las imágenes ajustadas y no detectó alertas críticas. Persisten 54 altas sobre Debian y una media en Nginx. La ejecución remota de GitHub Actions está pendiente. [Validación Docker y frontend](06-preparacion-docker.md)

El worker Linux y el scheduler persistente fueron verificados con una imagen existente y Redis efímero. Se comprobó la ejecución en un proceso hijo, la ausencia de duplicados al reiniciar, los reintentos diferidos, el registro de un fallo controlado, la redacción y el cierre por SIGTERM. [Verificación de RQ](05-worker-scheduler.md)

## Aislamiento de Playwright

El primer preflight abortó al encontrar guiones bajos sin escapar en el permiso de esquema. Tras la corrección manual del propietario, el preflight de solo lectura confirmó HTTP 200 en `/api/health`, `database=raiz_andina_e2e`, base activa exacta y privilegios exclusivos de `raiz_andina_e2e`@`localhost`. Se conservó `SELECT DATABASE()` antes de cada operación destructiva. [Comodines en permisos MySQL](https://dev.mysql.com/doc/refman/8.0/en/partial-revokes.html)

La opción `PW_E2E_DB=0` ahora conserva la base de prueba sin reiniciarla y exige el mismo aislamiento. CI usa un MySQL efímero con el mismo nombre de base. Se verificó que el script de arranque de la imagen MySQL 8 escapa los guiones bajos en el grant inicial. Tras pasar el preflight, se ejecutó la suite sin `@mp` con Flask 3.1.3 y Flask-SocketIO 5.4.1. Se omitió el caso de subida a Cloudinary. El correo usó archivos de prueba, Redis fue simulado y los casos `@mp` quedaron fuera de la selección. Las bases originales y las imágenes de Cloudinary quedaron fuera de las pruebas. [Actividad 1](../actividad-1-validacion-e2e.md)

Esta fue la guía para la corrección manual del permiso de `raiz_andina_e2e`@`localhost`, con `partial_revokes=0`.

```powershell
$sql = @'
GRANT ALL PRIVILEGES ON `raiz\_andina\_e2e`.* TO 'raiz_andina_e2e'@'localhost';
REVOKE ALL PRIVILEGES ON `raiz_andina_e2e`.* FROM 'raiz_andina_e2e'@'localhost';
SHOW GRANTS FOR 'raiz_andina_e2e'@'localhost';
'@
mysql.exe --user=root --password --execute=$sql
```

El propietario confirmó `USAGE` global y el permiso sobre el esquema escapado. El preflight posterior pasó. No se ejecutaron sentencias de permisos desde la sesión de validación.

## Resultados en tiempo real

La sesión inicial se interrumpió con 44 casos aprobados y 2 fallidos registrados. Se conservaron su log y las trazas de ambos fallos. La continuación ejecutó únicamente los 126 casos restantes con `PW_E2E_DB=0`, tras verificar de nuevo la cuenta y la base. Terminó en 303,64 s con 115 aprobados, 10 fallidos y 1 omitido. En esa corrida histórica con Flask-SocketIO 5.4.1 se registraron 159 aprobados, 12 fallidos y 1 omitido entre los 172 seleccionados. El caso omitido fue la carga de imagen a Cloudinary. Los tres casos `@mp` quedaron excluidos. Ambos tramos desactivaron los reintentos automáticos.

El backend de Playwright registró el mismo `AttributeError` de la sesión de Flask que se reprodujo en pytest. Los fallos de navegador afectaron avisos de demora, lista de espera, reconexión de seguimiento, cuatro casos del KDS, atención de mesa y el aviso de fidelización. La prueba de accesibilidad de alertas falló al esperar el aviso en vivo. El caso móvil de alertas también falló al esperar el aviso. Se conservaron por separado las trazas de lista de espera y fidelización. Tras la autorización se instaló Flask-SocketIO 5.6.1. Los 39 casos antes fallidos de pytest y los 12 escenarios antes fallidos de Playwright aprobaron. La única regresión final de Playwright registró 171 aprobadas y una omitida de Cloudinary, sin fallos ni reintentos. El log final quedó sin el error de asignación de sesión. [Reporte dirigido](../../../../frontend/playwright-report/sprint3-socketio561-dirigida-20261129T183858/index.html) · [Reporte completo](../../../../frontend/playwright-report/sprint3-socketio561-final-20261129T184058/index.html)

- [Log del tramo inicial](../../../../frontend/test-results/sprint3-actividad2-20261129T180923-dd42fa.log) y [artefactos de sus dos fallos](../../../../frontend/test-results/sprint3-actividad2-20261129T180923-dd42fa/).
- [JSON de la continuación](../../../../frontend/test-results/sprint3-actividad2-20261129T180923-dd42fa-resumida.json) y [reporte HTML de la continuación](../../../../frontend/playwright-report/sprint3-actividad2-20261129T180923-dd42fa-resumida/index.html).

## Auditoría y revisión de secretos

`pip check` aprobó con las versiones actualizadas y durante el build Linux. `pip-audit` 2.10.1 terminó con cero avisos entre 66 paquetes de producción y 81 de desarrollo. La consulta inicial de PyPI había detectado nueve avisos productivos y uno de pruebas. npm pasó de 17 a 10 alertas de desarrollo y se mantuvo en cero alertas productivas. La validación local de la puerta que admite los dos avisos documentados de Jest pasó. [Auditoría de dependencias](04-dependencias-vulnerabilidades.md)

Se verificó que Git ignora los archivos de entorno reales. El escaneo de patrones en cambios de código encontró una coincidencia de conexión en una prueba unitaria preexistente, revisada como fixture. El escaneo revisó patrones de claves privadas, tokens y conexiones autenticadas sin imprimir valores. No había archivos preparados en el índice. El propietario corrigió el permiso E2E. La sesión de validación conservó las contraseñas y los archivos de entorno reales.

## Riesgos para una demostración pública

| Riesgo | Condición |
| --- | --- |
| Compatibilidad de Socket.IO | Resuelta en local. Flask-SocketIO 5.6.1 pasó las regresiones dirigidas y las suites completas de pytest y Playwright. |
| Vulnerabilidades de la base del backend | Quedan 54 avisos altos de Debian. Revisar la corrección de libzstd1 y la exposición de los hallazgos restantes antes de publicar. |
| Contraseña E2E expuesta previamente | El aislamiento ya está verificado. Queda pendiente la rotación manual, sin reutilizar la contraseña en otros entornos. |
| TLS real de Azure MySQL y compatibilidad real de Upstash | Bloquean el despliegue. Verificar cadena de confianza, hostname, migración, transacciones de RQ, límite de consumo y Pub/Sub. |
| Logs externos, Sentry y cabeceras de Cloudflare | Bloquean habilitar telemetría externa con datos públicos hasta comprobar redacción, origen confiable y protección del proxy. |
| JWT en localStorage | Admite una demostración controlada con cuentas efímeras y datos ficticios. Mantener evaluación de XSS pendiente antes de admitir usuarios reales. |
| Revocaciones perdidas en Redis y sockets existentes | Admite una demostración controlada con cuentas de prueba. Para usuarios reales quedan pendientes la revocación durable y la revalidación de conexiones abiertas. |
| Mercado Pago TEST | Bloquea la demostración de pagos hasta verificar que front, backend y webhook usan credenciales TEST compatibles. |
| Cloudinary | Bloquea validar las operaciones con medios reales hasta disponer de un entorno de prueba independiente. |
| SMTP | Bloquea demostrar entrega de correos hasta probar STARTTLS y el remitente autorizado. |

## Reportes

- [JUnit de pytest final](../../../../backend/venv/sprint3-cierre-20261129/socketio561-final-20261129T184053.xml) · [JSON de Playwright final](../../../../frontend/test-results/sprint3-socketio561-final-20261129T184058.json) · [Escaneo del backend actualizado](../../../../backend/venv/sprint3-audit-20261129/imagenes/trivy-backend-socketio561.json).
- Cobertura histórica: `backend/venv/sprint3-cierre-20261129/coverage.xml` y `backend/venv/sprint3-cierre-20261129/htmlcov/index.html` corresponden a la corrida anterior al ajuste de Socket.IO. El reporte de referencia anterior está en `backend/coverage.xml`.
- Auditorías: `backend/venv/sprint3-audit-20261129/` y su subdirectorio `imagenes/`.
- Frontend: `frontend/coverage/lcov-report/index.html`.
- Contratos: [OpenAPI](../../../openapi/openapi.json).
- Estado de pasos y cambios: [Resumen consolidado](RESUMEN.md).

La Actividad 2 queda cerrada en alcance técnico local. Antes de producción queda la revisión de los hallazgos del sistema base y la validación en nube. La Actividad 3 queda sin iniciar.
