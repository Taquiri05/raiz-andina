# Sprint 3 · Actividad 2.6 · Docker y Cloudflare Pages

**29 de noviembre de 2026 · Lima**

## Docker

El backend fija el digest de Python 3.13 slim, usa los manifiestos de producción, ejecuta como usuario `app` y valida el almacén de CA. El contexto y los `COPY` se limitan a código, migraciones y documentos OpenAPI necesarios. El target `desarrollo` de Compose incorpora el seed local. El target por defecto `produccion` lo omite. Los temporales, entornos, configuraciones reales y correos archivados quedan fuera de la imagen. El directorio de trabajo de datos se crea vacío. Gunicorn conserva un worker `gthread` de ocho hilos con soporte WebSocket.

Mismas capas de runtime para web, worker, scheduler y migraciones. La etapa futura de CD debe esperar que la ejecución identificada del job de migración alcance `Succeeded` antes de actualizar servicios y verificar sus sondas. [Ejecuciones de Azure Container Apps Jobs](https://learn.microsoft.com/en-us/azure/container-apps/jobs)

`docker compose config --quiet` y `docker buildx build --check` pasaron en la primera validación. Tras la autorización se construyeron ambas imágenes locales. Docker Scout v1.17.0 pidió autenticación. Trivy 0.76.2 escaneó gratuitamente los archivos locales de las imágenes, sin acceso al socket Docker. [Docker Scout](https://docs.docker.com/reference/cli/docker/scout/cves/) · [Trivy 0.76.2](https://github.com/aquasecurity/trivy/releases/tag/v0.76.2)

| Imagen | Primera construcción | Construcción ajustada |
| --- | --- | --- |
| Backend Debian 13.8 | 237 hallazgos, 59 altos y 0 críticos | 229 hallazgos del sistema, 54 altos, 79 medios, 81 bajos y 15 sin clasificación. 0 críticos y 0 de paquetes Python. Usuario `app`, 14 capas y 91 841 107 bytes. |
| Frontend Nginx | 235 hallazgos, 74 altos y 3 críticos | 1 medio, 0 altos y 0 críticos sobre Alpine 3.24.4. 9 capas y 17 887 762 bytes. |

Se retiraron pip y su wheel de arranque del runtime después de `pip check`. Trivy dejó de detectar los ocho avisos Python procedentes de las herramientas de instalación. Se reemplazó la base de Nginx 1.27 por Nginx 1.30.8 estable, variante Alpine slim con digest fijo. Queda CVE-2026-4738 en zlib. En Debian queda CVE-2026-124851 en libzstd1 con corrección listada como `1.5.7+dfsg-1+deb13u1`. Los otros hallazgos altos de Debian figuran sin corrección en el informe. Los conteos corresponden a pares de paquete y aviso. Los archivos JSON se guardaron en `backend/venv/sprint3-audit-20261129/imagenes`. [Versiones de Nginx](https://nginx.org/en/download.html)

Se verificaron las etiquetas `raiz-andina-backend:actividad2-cierre-ajustada` y `raiz-andina-frontend:actividad2-cierre-ajustada` en una red interna. Gunicorn ejecutó como usuario sin privilegios y con CA disponible. El árbol de la aplicación quedó libre de archivos de entorno reales, llaves, seed, tests y correos guardados. Nginx sirvió rutas profundas. El job Alembic llegó a `d4a9c1e7b3f2` en un MySQL desechable con TLS obligatorio. Worker y scheduler procesaron un trabajo inocuo en Redis TLS. Liveness devolvió 200 y readiness 503 cuando se detuvo ese Redis.

Tras actualizar Flask-SocketIO se reconstruyó únicamente el backend. La etiqueta `raiz-andina-backend:actividad2-socketio561` contiene 5.6.1, tiene 14 capas, ocupa 91 843 110 bytes y ejecuta como usuario app. Trivy 0.76.2 registró 229 hallazgos del sistema Debian, incluidos 54 altos y cero críticos. El analizador Python registró cero hallazgos. El resultado reproduce los conteos de la imagen backend anterior. El informe es backend/venv/sprint3-audit-20261129/imagenes/trivy-backend-socketio561.json. El frontend conserva el escaneo anterior porque su imagen no cambió.

## Cloudflare Pages

Raíz `frontend`, Node 24.11.1, instalación con `npm ci`, build `npm run build:public` y salida `dist`. El build valida un origen HTTPS de API no local con ruta exacta `/api` y solo acepta las variables `VITE_*` públicas declaradas. Genera `_headers` con el origen HTTPS y WSS, Cloudinary, Mercado Pago y Nominatim. La CSP se emite en modo de reporte hasta comprobar todos los servicios en preproducción. El flag `VITE_MP_MODO_PRUEBA` habilita las ayudas visuales y la validación de datos de prueba. La pasarela TEST se selecciona por las credenciales independientes de frontend y backend. [Entorno de Pages](https://developers.cloudflare.com/pages/configuration/build-image/) · [Cabeceras de Pages](https://developers.cloudflare.com/pages/configuration/headers/)

El entorno reinstalado compiló los perfiles local y público con Vite 6.4.6. El perfil público rechazó la API local, generó las cabeceras con HTTPS y WSS y dejó el fallback de SPA habilitado. Una vista previa en loopback devolvió `index.html` y HTTP 200 para tres rutas profundas. El build público produjo un chunk de 1152,59 kB minificado y 351,28 kB gzip. Vite también detectó una importación dinámica de `authService` junto a importaciones estáticas. Dividir por rutas es una optimización pendiente de validar con E2E. Se conserva Nginx para el entorno local. [Fallback de SPA en Pages](https://developers.cloudflare.com/pages/configuration/serving-pages/)

Archivos de este paso: `backend/Dockerfile`, `backend/.dockerignore`, `docker-compose.yml`, `frontend/Dockerfile`, `frontend/vite.config.js`, `frontend/.node-version`, `frontend/.env.example`, `frontend/package.json` y [guía de despliegue](../../../despliegue.md).
