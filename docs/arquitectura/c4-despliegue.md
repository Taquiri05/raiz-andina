# Modelo C4 y despliegue de Raíz Andina

Láminas horizontales de la arquitectura objetivo de Sprint 3. Los archivos Draw.io contienen nodos, textos, límites y conectores editables. Las exportaciones sirven para presentar o insertar en el informe.

| Vista | Draw.io editable | SVG | PNG 4K |
| --- | --- | --- | --- |
| Contexto del sistema | [Draw.io](diagramas/c4-contexto.drawio) | [SVG](diagramas/c4-contexto.svg) | [PNG](diagramas/c4-contexto.png) |
| Contenedores | [Draw.io](diagramas/c4-contenedores.drawio) | [SVG](diagramas/c4-contenedores.svg) | [PNG](diagramas/c4-contenedores.png) |
| Despliegue físico en AWS | [Draw.io](diagramas/despliegue-aws.drawio) | [SVG](diagramas/despliegue-aws.svg) | [PNG](diagramas/despliegue-aws.png) |

## C4 nivel 1 · Contexto

Cinco roles de usuario y los servicios de negocio. Sentry se muestra como integración opcional. La SPA consulta Nominatim directamente desde el navegador para resolver coordenadas.

## C4 nivel 2 · Contenedores

SPA React, API Flask y Socket.IO, worker RQ, scheduler y migración Alembic del monolito modular. Las filas inferiores identifican el origen y el destino de los flujos que comparten almacenamiento o integraciones.

## C4 · Despliegue objetivo

En `us-east-2`, Cloudflare Pages sirve el frontend y Cloudflare DNS/proxy envía API y WSS al ALB. El servicio web en ECS Fargate ARM64 escala de 2 a 10 tareas. RDS MySQL 8.4 LTS y ElastiCache Valkey 9.0 en `cache.t4g.small` son privados. GitHub Actions orquesta CodeBuild y promueve desde ECR el digest ARM64 después de validar la salida de la migración. Los roles de ECS, políticas de TLS, afinidad y pendientes se detallan en la [guía de despliegue](../despliegue.md).

Las láminas representan el diseño aprobado. El despliegue y la capacidad quedan pendientes de validación en AWS. Se empleó la biblioteca AWS4 de Draw.io y la iconografía de tecnologías de Simple Icons. [Iconos de AWS](https://aws.amazon.com/architecture/icons/) · [Simple Icons](https://simpleicons.org/)

