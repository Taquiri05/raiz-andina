# Revisión de vulnerabilidades Debian del backend

Base de comparación: Trivy 0.76.2 sobre la imagen de la Actividad 2 (`actividad2-socketio561`, Debian 13.8). Los 54 hallazgos altos se cuentan por par paquete y CVE. Son 14 CVE distintos en 22 paquetes binarios. [Escaneo de origen](../../../../backend/venv/sprint3-audit-20261129/imagenes/trivy-backend-socketio561.json)

| Paquete fuente y binarios | CVE y cantidad de pares | Exposición en la topología objetivo | Decisión |
| --- | --- | --- | --- |
| OpenSSL, `libssl3t64`, `openssl`, `openssl-provider-legacy` | CVE-2026-107494, CVE-2026-124709 · 6 | Requieren QUIC. Cloudflare y el ALB terminan TLS de entrada. Gunicorn recibe HTTP/TCP y los clientes de RDS, Redis y SMTP usan TLS sobre TCP. | Prioridad alta si cambia el transporte. Mantener el backend sin listener QUIC y actualizar cuando Debian publique una corrección. |
| Zstandard, `libzstd1` | CVE-2026-124851 · 1 | Divulgación al descomprimir contenido no confiable y devolver la salida. No se identificó esa operación en las rutas públicas revisadas. | Corregir con el paquete de seguridad de Debian `1.5.7+dfsg-1+deb13u1` o posterior. [Debian Security Tracker](https://security-tracker.debian.org/tracker/CVE-2026-124851) |
| SQLite, `libsqlite3-0` | CVE-2026-119373, CVE-2026-119374, CVE-2026-119379 · 3 | Requieren funciones FTS5 o entradas SQLite manipuladas. El backend desplegado usa MySQL. | Mantener configuración productiva en RDS y excluir archivos o bases SQLite no confiables. |
| util-linux, `bsdutils`, `libblkid1`, `liblastlog2-2`, `libmount1`, `libsmartcols1`, `libuuid1`, `login`, `mount`, `util-linux` | CVE-2026-76642, CVE-2026-78408, CVE-2026-78409, CVE-2026-78410 · 36 | Operaciones locales de montaje o cgroups. Debian atribuye el aviso a binarios de una misma fuente. La API no ejecuta esas operaciones. | Ejecutar como `app`, mantener tareas sin modo privilegiado ni montajes del host. |
| systemd, `libsystemd0`, `libudev1` | CVE-2026-16742 · 2 | Escalada local en `systemd-homed`. La imagen ejecuta Gunicorn, RQ o Alembic. | Mantener `systemd-homed` fuera de la ejecución de tareas. |
| ACL, `libacl1` | CVE-2026-54369 · 1 | Escalada local mediante operaciones ACL sobre rutas. | Conservar ejecución sin root y aislar montajes y archivos de entrada. |
| ncurses, `libncursesw6`, `libtinfo6`, `ncurses-base`, `ncurses-bin` | CVE-2025-69720 · 4 | Procesamiento de entradas de terminal. Los servicios se ejecutan sin terminal interactiva. | Mantener el contenedor sin TTY en tareas ECS y evitar datos de terminal no confiables. |
| Perl, `perl-base` | CVE-2026-9538 · 1 | Requiere procesamiento mediante `Archive::Tar`. Gunicorn, RQ y Alembic usan Python. | Evitar procesar archivos no confiables con herramientas Perl en el contenedor. |

La clasificación considera el camino de entrada y los procesos del diseño documentado. Se conservan los avisos en Trivy. Los 53 pares restantes carecían de versión corregida en el informe original.

## Correcciones y escaneo comparativo

El Dockerfile conserva el digest base y actualiza los paquetes instalados con los repositorios oficiales de Debian. La compilación exige como mínimo `libzstd1 1.5.7+dfsg-1+deb13u1`. También se actualizaron `login.defs` y `passwd` a `1:4.17.4-2+deb13u1`. [Debian Security Tracker, shadow](https://security-tracker.debian.org/tracker/CVE-2026-135901)

Trivy 0.76.2 usó la misma base de vulnerabilidades que el escaneo anterior, actualizada el 29/11/2026 a las 12:59 UTC. Se compararon pares paquete y CVE.

| Imagen | Debian total | Críticos | Altos | Medios | Bajos | Sin clasificación | Python |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Actividad 2, AMD64 | 229 | 0 | 54 | 79 | 81 | 15 | 0 |
| Actividad 3, AMD64 | 226 | 0 | 53 | 79 | 81 | 13 | 0 |
| Actividad 3, ARM64 | 226 | 0 | 53 | 79 | 81 | 13 | 0 |

En AMD64 desaparecieron CVE-2026-124851 y los dos pares de CVE-2026-135901 atribuidos a `login.defs` y `passwd`. Los 53 altos restantes carecen de versión corregida en el escaneo. [JSON AMD64](../../../../backend/venv/sprint3-audit-20261129/imagenes/trivy-backend-actividad3-amd64.json)

ARM64 registró 53 altos, con 0 versiones corregidas listadas. El conjunto de pares paquete y CVE de Debian coincidió entre ambas arquitecturas. [JSON ARM64](../../../../backend/venv/sprint3-audit-20261129/imagenes/trivy-backend-actividad3-arm64.json)

## Pruebas de humo de imagen

La imagen AMD64 se construyó con el objetivo `produccion` y su `pip check` aprobó. Se comprobó ejecución como `app`, arquitectura, CA y verificación de nombre, Flask-SocketIO 5.6.1, bcrypt, AES-GCM y Pillow. Gunicorn respondió HTTP 200 en `/api/health/live` y abrió una sesión Socket.IO por sondeo. Se importaron worker y scheduler y Alembic mostró `d4a9c1e7b3f2 (head)`. Se usó configuración productiva ficticia, loopback y contenedor sin red, sin aplicar migraciones ni conectar a MySQL, Redis o integraciones reales.

AMD64 conservó las mismas 67 versiones Python que la imagen de referencia. El primer intento de humo seleccionó el perfil de pruebas, que requiere fakeredis de desarrollo. El intento con configuración productiva aislada completó el chequeo. Las suites completas quedaron fuera de esta verificación.

## Compatibilidad ARM64

Docker Buildx compiló y cargó las variantes del mismo Dockerfile, con las mismas 67 versiones de Python. La ejecución local ARM64 usó emulación sobre AMD64. Se verificaron el usuario sin privilegios, las dependencias nativas, la revisión Alembic y el arranque de Gunicorn con salud HTTP 200 y sondeo Socket.IO. El primer límite de 90 s resultó demasiado corto bajo emulación. Alembic mostró la revisión esperada en un chequeo aislado y la prueba HTTP aprobó con un margen compatible con la emulación. Todos los chequeos usaron contenedores sin red. La ejecución en un servicio ECS real queda pendiente.

| Plataforma | Etiqueta local | ID de imagen |
| --- | --- | --- |
| linux/amd64 | raiz-andina-backend:actividad3-debian-amd64 | sha256:7d9e20335ca96452f409dc41c4494427d102890b117a7bf8a35d720a592d950b |
| linux/arm64 | raiz-andina-backend:actividad3-debian-arm64 | sha256:5d510ff6fb622cde0e1ae1c0c6e4eff52ecb04dc2cb7dde609a1647098bed21b |
