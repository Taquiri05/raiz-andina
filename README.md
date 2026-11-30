<div align="center">

<img src="frontend/public/brand/logo-116.png" alt="Logo de Raíz Andina" width="104" height="104">

# Raíz Andina

**Sistema multisede de pedidos, reservas y operación de restaurantes**

Universidad Nacional de San Cristóbal de Huamanga · IS-488 Arquitectura de Software · Sprint 3

[![Abrir Raíz Andina](docs/evidencias/sprint3/galeria/badges/abrir.svg)](https://raiz-andina.com)

[Acceso alternativo en Cloudflare Pages](https://raiz-andina-33q.pages.dev) · [Estado de la API](https://api.raiz-andina.com/api/health/ready)

![Python](docs/evidencias/sprint3/galeria/badges/python.svg) ![Flask](docs/evidencias/sprint3/galeria/badges/flask.svg) ![React](docs/evidencias/sprint3/galeria/badges/react.svg) ![Tailwind CSS](docs/evidencias/sprint3/galeria/badges/tailwind-css.svg) ![MySQL](docs/evidencias/sprint3/galeria/badges/mysql.svg) ![Valkey](docs/evidencias/sprint3/galeria/badges/valkey.svg)






![AWS](docs/evidencias/sprint3/galeria/badges/aws.svg) ![Cloudflare Pages](docs/evidencias/sprint3/galeria/badges/cloudflare.svg) ![Docker](docs/evidencias/sprint3/galeria/badges/docker.svg) [![GitHub Actions](docs/evidencias/sprint3/galeria/badges/github-actions.svg)](.github/workflows/ci.yml) ![Entrega Sprint 3](docs/evidencias/sprint3/galeria/badges/sprint-3.svg)





</div>

## Índice

- [Información académica](#información-académica)
- [Sistema y roles](#sistema-y-roles)
- [Galería de la aplicación](#galería-de-la-aplicación)
- [Arquitectura implementada](#arquitectura-implementada)
- [Infraestructura desplegada](#infraestructura-desplegada)
- [Pruebas y resultados](#pruebas-y-resultados)
- [Entregables del Sprint 3](#entregables-del-sprint-3)
- [Integración y despliegue](#integración-y-despliegue)
- [Historial académico](#historial-académico)

## Información académica

| Campo | Información |
| --- | --- |
| Universidad | Universidad Nacional de San Cristóbal de Huamanga |
| Escuela profesional | Escuela Profesional de Ingeniería de Sistemas |
| Asignatura | IS-488 Arquitectura de Software |
| Docente | Ing. Lizbeth Jaico Quispe |
| Autor | Jhonatan Conde Taquiri |
| Entrega | Sprint 3 · Año académico 2026 |
| Metodología | Scrum adaptado y Spec-Driven Development |

## Sistema y roles

**Raíz Andina** digitaliza la operación de un restaurante con varias sedes en Ayacucho. Reúne la carta, las reservas, los pedidos, los pagos de demostración, el inventario y la administración en un sistema web con acceso por rol y separación de operaciones por sede.

El proyecto busca mantener un pedido trazable desde su registro hasta su entrega, sincronizar sala y cocina, y facilitar la administración de los datos y permisos de cada sede. El cliente puede elegir una sede, consultar la carta, reservar una mesa, pedir para llevar, usar el carrito y consultar el estado del pedido.

| Rol | Operaciones principales |
| --- | --- |
| **Cliente** | Consulta carta y disponibilidad, reserva, realiza pedidos y sigue su estado. La carta también admite visitantes. |
| **Mozo** | Gestiona mesas, abre cuentas, envía pedidos a cocina por rondas, recibe avisos y registra el cobro presencial. |
| **Cocina** | Prioriza pedidos desde el tablero KDS y avanza sus estados de preparación. |
| **Administrador de sede** | Gestiona catálogo, categorías, portadas, mesas, inventario, pedidos y reportes de su sede. |
| **Superadministrador** | Administra sedes, cuentas, parámetros, fidelización, auditoría y reportes globales. |

## Galería de la aplicación

Capturas de la interfaz Raíz Andina con datos sintéticos de demostración. Las pantallas de pago y seguimiento ilustran la interfaz. Los resultados de transacciones se documentan en [Pruebas y resultados](#pruebas-y-resultados).

[![Página principal de Raíz Andina con la portada de Ayacucho](docs/evidencias/sprint3/galeria/portada.webp)](docs/evidencias/sprint3/galeria/portada.webp)

| Carta digital | Responsive móvil |
| --- | --- |
| [![Carta con buscador, categorías, filtros y productos](docs/evidencias/sprint3/galeria/carta.webp)](docs/evidencias/sprint3/galeria/carta.webp) | <a href="docs/evidencias/sprint3/galeria/movil.webp"><img src="docs/evidencias/sprint3/galeria/movil.webp" alt="Portada y navegación en una pantalla móvil de 390 píxeles" width="168"></a> |

| Superadministrador | Administrador de sede |
| --- | --- |
| [![Panel global de gestión de sedes](docs/evidencias/sprint3/galeria/superadmin.webp)](docs/evidencias/sprint3/galeria/superadmin.webp) | [![Panel de productos y catálogo de una sede](docs/evidencias/sprint3/galeria/admin-sede.webp)](docs/evidencias/sprint3/galeria/admin-sede.webp) |

| Cocina | Mozo |
| --- | --- |
| [![Tablero de cocina con pedidos por estado](docs/evidencias/sprint3/galeria/cocina.webp)](docs/evidencias/sprint3/galeria/cocina.webp) | [![Vista del salón con mesas libres y ocupadas](docs/evidencias/sprint3/galeria/mozo.webp)](docs/evidencias/sprint3/galeria/mozo.webp) |

| Pago en modo de prueba | Seguimiento de pedido |
| --- | --- |
| [![Métodos de pago disponibles para un pedido de demostración](docs/evidencias/sprint3/galeria/pago.webp)](docs/evidencias/sprint3/galeria/pago.webp) | [![Estado y resumen de un pedido de demostración](docs/evidencias/sprint3/galeria/seguimiento.webp)](docs/evidencias/sprint3/galeria/seguimiento.webp) |

## Arquitectura implementada

El backend es un **monolito modular** en Python y Flask. Cada módulo aplica **Clean Architecture** con dominio, casos de uso, adaptadores de infraestructura y presentación. La SPA en React, Vite y Tailwind CSS consume la API REST. Socket.IO distribuye cambios de pedidos, cocina y salón. El worker RQ y el scheduler se ejecutan como procesos separados.

| Decisión o patrón | Aplicación |
| --- | --- |
| Puertos y adaptadores | Los casos de uso de Pagos llaman a un contrato. El adaptador de infraestructura implementa las operaciones de Mercado Pago. |
| Fábrica e inyección de dependencias | La composición conecta los casos de uso con la pasarela, repositorios y servicios configurados. |
| Repository y Unit of Work | SQLAlchemy concentra la persistencia y coordina las escrituras transaccionales. |
| Publicación y suscripción | Los cambios se emiten tras confirmar la transacción. Socket.IO y Valkey distribuyen los eventos. |

[Especificación de arquitectura](.kiro/specs/architecture.md) · [SOLID y patrones](docs/arquitectura/solid-y-patrones.md) · [Base de datos y caché](docs/arquitectura/base-de-datos-y-cache.md) · [OpenAPI](docs/openapi/openapi.json)

| C4 · Contexto | C4 · Contenedores |
| --- | --- |
| [![Personas y sistemas externos que interactúan con Raíz Andina](docs/arquitectura/diagramas/c4-contexto.png)](docs/arquitectura/diagramas/c4-contexto.png) | [![SPA, API, procesos RQ, almacenamiento e integraciones](docs/arquitectura/diagramas/c4-contenedores.png)](docs/arquitectura/diagramas/c4-contenedores.png) |
| [Draw.io](docs/arquitectura/diagramas/c4-contexto.drawio) · [PNG](docs/arquitectura/diagramas/c4-contexto.png) · [SVG](docs/arquitectura/diagramas/c4-contexto.svg) | [Draw.io](docs/arquitectura/diagramas/c4-contenedores.drawio) · [PNG](docs/arquitectura/diagramas/c4-contenedores.png) · [SVG](docs/arquitectura/diagramas/c4-contenedores.svg) |

| C4 · Componentes de Pagos | Despliegue físico en AWS |
| --- | --- |
| [![Blueprint, servicio de Pagos, dominio y adaptadores dentro de la API](docs/arquitectura/diagramas/c4-componentes-pagos.png)](docs/arquitectura/diagramas/c4-componentes-pagos.png) | [![Cloudflare Pages, CloudFront, ALB interno, ECS y capa privada de datos](docs/arquitectura/diagramas/despliegue-aws.png)](docs/arquitectura/diagramas/despliegue-aws.png) |
| [Draw.io](docs/arquitectura/diagramas/c4-componentes-pagos.drawio) · [PNG](docs/arquitectura/diagramas/c4-componentes-pagos.png) · [SVG](docs/arquitectura/diagramas/c4-componentes-pagos.svg) | [Draw.io](docs/arquitectura/diagramas/despliegue-aws.drawio) · [PNG](docs/arquitectura/diagramas/despliegue-aws.png) · [SVG](docs/arquitectura/diagramas/despliegue-aws.svg) |

La vista de componentes explica el flujo de cobro y conciliación del módulo Pagos dentro de la API. El [índice de diagramas](docs/arquitectura/c4-despliegue.md) reúne las cuatro vistas y sus archivos fuente.

## Infraestructura desplegada

**Dos réplicas web activas** en la verificación del 30/11/2026. Application Auto Scaling está configurado para escalar horizontalmente de **2 a 10** tareas web. Hay un worker y un scheduler independientes. Los servicios regionales están en AWS Ohio, `us-east-2`.

| Servicio | Función en Raíz Andina |
| --- | --- |
| **Cloudflare Pages** | Sirve el frontend estático, publicado mediante Direct Upload. |
| **Dominio propio, DNS y HTTPS** | Cloudflare DNS resuelve `raiz-andina.com` y el subdominio de API. Pages y CloudFront atienden HTTPS en sus respectivos dominios. |
| **Amazon CloudFront** | Recibe el tráfico público de API y WebSocket y lo reenvía al origen VPC. |
| **VPC Origin y Application Load Balancer** | Conectan CloudFront con el ALB interno. El ALB distribuye solicitudes y verifica la salud de las tareas web. |
| **Amazon ECS Fargate** | Ejecuta la API Flask/Socket.IO, el worker RQ y el scheduler en tareas Linux ARM64. Alembic se ejecuta como tarea puntual cuando cambia el esquema. |
| **Amazon ECR** | Almacena la imagen Docker que ECS consume por digest y registra el escaneo de esa imagen. |
| **Amazon RDS MySQL** | Persiste datos transaccionales en red privada. La revisión de entrega registró MySQL 8.4.13. |
| **Amazon ElastiCache Valkey** | Coordina caché, colas RQ y Pub/Sub de Socket.IO. La revisión registró Valkey 9.0.0 en red privada. |
| **AWS Systems Manager Parameter Store** | Proporciona parámetros y secretos referenciados por las definiciones de tarea de ECS. |
| **Amazon CloudWatch** | Centraliza logs y señales de los servicios y permite comprobar el despliegue y los procesos RQ. |
| **Cloudinary** | Aloja y entrega imágenes de productos y portadas. |
| **Mercado Pago Sandbox** | Proveedor configurado para pagos de prueba. El backend consulta el estado del pago para la conciliación. |

[Evidencia de operación en AWS](docs/evidencias/sprint3/actividad-3/RESUMEN.md) · [Configuración del dominio y CloudFront](docs/despliegue-cloudfront.md)

## Pruebas y resultados

### Validaciones locales e históricas

| Área | Resultado documentado | Evidencia |
| --- | --- | --- |
| **Backend · pytest** | **2412 aprobadas** en la regresión local del cierre técnico con Flask-SocketIO 5.6.1. Esa corrida se ejecutó sin medición de cobertura. | [Validación final](docs/evidencias/sprint3/actividad-2/08-validacion-final.md) |
| **Frontend · Jest y Vite** | **190 aprobadas en 20 suites**. Compilaciones local y pública verificadas. | [Pruebas y compilación](docs/evidencias/sprint3/actividad-2/08-validacion-final.md) |
| **E2E · Playwright** | **171 aprobadas y 1 omitida** de 172 casos seleccionados sin `@mp`. La omisión corresponde a la subida de imagen a Cloudinary. | [Cierre E2E](docs/evidencias/sprint3/actividad-2/08-validacion-final.md) |
| **Cinco roles** | La regresión local cubrió interacción de cliente, mozo, cocina, administrador de sede y superadministrador, además de acceso por rol. | [Recorridos y pruebas](docs/evidencias/sprint3/galeria/README.md#cobertura-funcional-por-rol) |
| **Seguridad** | Validaciones de autenticación, revocación, orígenes CORS y TLS con entornos de prueba. | [Seguridad](docs/evidencias/sprint3/actividad-2/02-seguridad-aplicacion.md) · [TLS](docs/evidencias/sprint3/actividad-2/03-conexiones-tls.md) |
| **Mercado Pago Sandbox** | La prueba local de tarjeta quedó aprobada en el proveedor y en la aplicación, con `live_mode=false`. | [Pago Sandbox local](docs/evidencias/sprint3/actividad-3/pago-sandbox-mercadopago.md) |
| **Responsive** | La revisión en Chromium cubrió **15 anchos**, de 320 a 3840 px, y **255 combinaciones de ruta y ancho** con datos sintéticos. | [Alcance y capturas](docs/evidencias/sprint3/galeria/README.md#validación-responsive) |
| **Carga · Locust** | Historial local E4 con **2000 usuarios virtuales, 568 339 solicitudes, 0 errores y p95 global de 7,4 s**. La validación de ese objetivo en AWS sigue pendiente. | [Informe histórico](docs/evidencias/carga/RESUMEN.md) |

### Validaciones en AWS

| Área | Resultado documentado | Evidencia |
| --- | --- | --- |
| **Disponibilidad** | El frontend, las sondas de salud y la lectura pública de sedes respondieron HTTP 200. ECS registró dos destinos web saludables, un worker y un scheduler. | [Verificación de la entrega](docs/evidencias/sprint3/actividad-3/RESUMEN.md#verificación-de-la-entrega) |
| **Seguridad** | La revisión de CloudFront registró controles de CORS, acceso a rutas protegidas y limitación de inicio de sesión. El escaneo del digest publicado registró 0 hallazgos críticos, 0 altos y 1 medio. | [Pruebas de entrada y escaneo ECR](docs/evidencias/sprint3/actividad-3/despliegue-aws-20261129.md) |
| **Tiempo real** | La entrada en AWS aceptó sondeo y upgrade WebSocket HTTP 101. Sigue pendiente la prueba de entrega de un mismo evento a clientes conectados a tareas web distintas. | [Pruebas de la entrada](docs/evidencias/sprint3/actividad-3/despliegue-aws-20261129.md#4-pruebas-de-seguridad-de-la-entrada) |
| **Mercado Pago Sandbox desde AWS** | ECS confirmó la referencia de configuración de Mercado Pago en web y worker. La evidencia disponible en AWS acredita configuración. La transacción aprobada documentada corresponde a la prueba local. | [Estado en ECS](docs/evidencias/sprint3/actividad-3/RESUMEN.md#verificación-de-la-entrega) |

## Entregables del Sprint 3

| Requisito de la entrega | Documento o evidencia |
| --- | --- |
| Arquitectura técnica implementada | [Especificación](.kiro/specs/architecture.md) · [Decisiones y patrones](docs/arquitectura/solid-y-patrones.md) |
| Diagramas C4 y despliegue | [Contexto, contenedores, componentes y despliegue](docs/arquitectura/c4-despliegue.md) |
| Plataforma de despliegue AWS y Cloudflare | [Arquitectura de despliegue](docs/despliegue.md) · [Dominio y entrada pública](docs/despliegue-cloudfront.md) |
| Procedimiento reproducible de integración y despliegue | [Integración y despliegue manual](docs/despliegue.md#6-integración-y-despliegue-manual) |
| README y evidencias del sistema desplegado | [Aplicación](https://raiz-andina.com) · [Evidencia y recorrido de cinco minutos](docs/evidencias/sprint3/actividad-3/RESUMEN.md) |
| Repositorio Git de la entrega | [Rama `sprint3/despliegue`](https://github.com/Taquiri05/raiz-andina/tree/sprint3/despliegue) |

## Integración y despliegue

### Entorno local

El entorno utiliza Python 3.13, Node.js 24.11.1, MySQL 8 y Redis. Docker Compose levanta los servicios locales, incluidas las migraciones y los procesos RQ. Usa las plantillas de [raíz](.env.example), [backend](backend/.env.example) y [frontend](frontend/.env.example) según el modo de arranque. Los valores privados se gestionan fuera de Git.

```powershell
git clone --branch sprint3/despliegue https://github.com/Taquiri05/raiz-andina.git
Set-Location raiz-andina
Copy-Item .env.example .env
```

Completa la configuración privada local antes de ejecutar `docker compose up --build`. Para ejecutar Flask y Vite por separado, iniciar MySQL y Redis, configurar el backend, instalar `requirements.txt`, aplicar `flask db upgrade` y ejecutar `python run.py`. Desde `frontend`, ejecutar `npm ci` y `npm run dev`. [Guía de Docker e integración](docs/ci-docker.md)

Swagger UI está disponible en `/apidocs/` cuando se habilita en local. El [contrato OpenAPI](docs/openapi/openapi.json) está versionado.

### Flujo manual de publicación

| Paso | Operación | Referencia |
| --- | --- | --- |
| 1. Preparar la revisión | Identificar el SHA aprobado, instalar desde los manifiestos y configurar referencias de entorno. | [Guía de integración](docs/despliegue.md) |
| 2. Construir y publicar la imagen | Docker Buildx construye el objetivo `aws` para Linux ARM64. Publicar en ECR con autorización y registrar el digest y su escaneo. | [Script de construcción](backend/scripts/construir_imagen_aws.ps1) |
| 3. Migrar y actualizar ECS | Si cambia el esquema, ejecutar Alembic como tarea independiente y validar su salida antes de promover el digest a web, worker y scheduler. | [Procedimiento ECS](docs/despliegue-sandbox.md#5-pasos-del-despliegue) |
| 4. Compilar y publicar el frontend | Ejecutar `npm ci` y `npm run build:public` en `frontend` con el origen HTTPS de API y las variables públicas de Sandbox cuando correspondan. Publicar `dist` mediante Direct Upload. | [Configuración de Pages](docs/despliegue.md#4-frontend-en-cloudflare-pages) |
| 5. Verificar dominio y servicios | Comprobar DNS, TLS, readiness, CORS, lectura del catálogo y WebSocket. | [Entrada pública y verificación](docs/despliegue-cloudfront.md) |
| 6. Revertir si hay fallos | Recuperar las revisiones ECS anteriores compatibles con el esquema y la publicación anterior de Pages. Tratar cualquier reversión de datos de forma independiente. | [Verificación y reversión](docs/despliegue.md#6-integración-y-despliegue-manual) |

**Integración continua:** GitHub Actions ejecuta auditorías, pruebas y compilación con los workflows versionados. **Despliegue:** la entrega usa publicación manual en ECS y Cloudflare Pages. La automatización de CD con CodeBuild sigue pendiente. [Workflow de CI](.github/workflows/ci.yml) · [Workflow manual de referencia](.github/workflows/cd.yml)

## Historial académico

- [Sprint 2 · Entregables y evidencias](docs/evidencias-sprint2.md)
- [Sprint 3 · Acta histórica de pedidos y pagos](docs/sprints/sprint-3-pedidos-y-pagos.md)
- [Prototipo interactivo](docs/prototipo/README.md) y [sistema de diseño](docs/diseno/sistema-de-diseno.md)
- [Cobertura histórica de backend](docs/evidencias/cobertura-backend/RESUMEN.md) y [frontend](docs/evidencias/cobertura-frontend/RESUMEN.md)
- [Escenarios de calidad](docs/evidencias/escenarios/RESUMEN.md) y [resultados históricos de Locust](docs/evidencias/carga/RESUMEN.md)
