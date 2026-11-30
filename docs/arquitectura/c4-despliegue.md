# Modelo C4 y despliegue de Raíz Andina

Láminas horizontales de la arquitectura desplegada en el Sprint 3. Los archivos Draw.io contienen nodos, textos, límites y conectores editables. Las exportaciones sirven para presentar o insertar en el informe.

| Vista | Draw.io editable | SVG | PNG 4K |
| --- | --- | --- | --- |
| Contexto del sistema | [Draw.io](diagramas/c4-contexto.drawio) | [SVG](diagramas/c4-contexto.svg) | [PNG](diagramas/c4-contexto.png) |
| Contenedores | [Draw.io](diagramas/c4-contenedores.drawio) | [SVG](diagramas/c4-contenedores.svg) | [PNG](diagramas/c4-contenedores.png) |
| Componentes de Pagos | [Draw.io](diagramas/c4-componentes-pagos.drawio) | [SVG](diagramas/c4-componentes-pagos.svg) | [PNG](diagramas/c4-componentes-pagos.png) |
| Despliegue físico en AWS | [Draw.io](diagramas/despliegue-aws.drawio) | [SVG](diagramas/despliegue-aws.svg) | [PNG](diagramas/despliegue-aws.png) |

## C4 nivel 1 · Contexto

Cinco roles de usuario y los servicios de negocio. SMTP y Sentry se muestran como integraciones opcionales. La demostración utiliza correo en archivo. La SPA consulta Nominatim directamente desde el navegador para resolver coordenadas.

## C4 nivel 2 · Contenedores

SPA React, API Flask y Socket.IO, worker RQ, scheduler y migración Alembic del monolito modular. Las filas inferiores identifican el origen y el destino de los flujos que comparten almacenamiento o integraciones.

## C4 nivel 3 · Componentes de Pagos

Vista del flujo de cobro y conciliación dentro de la API Flask. El Blueprint llama al servicio de aplicación. El servicio aplica reglas de dominio y usa puertos para persistir con SQLAlchemy y consultar Mercado Pago Sandbox. La composición se encuentra en [workflow_bootstrap.py](../../backend/app/modules/pagos/workflow_bootstrap.py).

## C4 · Despliegue en AWS

Cloudflare Pages entrega el frontend. Cloudflare DNS apunta la API a Amazon CloudFront. CloudFront termina HTTPS/WSS y reenvía por el origen VPC al ALB interno, que entrega HTTP 5000 al servicio web. En `us-east-2`, ECS Fargate ARM64 ejecuta web, worker RQ y scheduler. El autoescalado de web está configurado entre 2 y 10 tareas. RDS MySQL 8.4 LTS y ElastiCache Valkey 9.0 (`cache.t4g.small`) están en subredes privadas. El backend se publica manualmente por digest de ECR. [Guía de despliegue](../despliegue.md) · [Evidencia y pendientes](../evidencias/sprint3/actividad-3/RESUMEN.md)

Se empleó la biblioteca AWS4 de Draw.io y la iconografía de tecnologías de Simple Icons. [Iconos de AWS](https://aws.amazon.com/architecture/icons/) · [Simple Icons](https://simpleicons.org/)

