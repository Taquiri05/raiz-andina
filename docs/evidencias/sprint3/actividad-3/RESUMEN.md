# Sprint 3 · Actividad 3 · Arquitectura de despliegue

**30/11/2026 · Aplicación desplegada para la demostración.** Cloudflare Pages sirve la SPA y Cloudflare DNS dirige la API a Amazon CloudFront. La entrada a la VPC usa el ALB interno. En AWS Ohio (`us-east-2`), ECS Fargate ARM64 ejecuta web, worker y scheduler. RDS MySQL 8.4 LTS y ElastiCache Valkey 9.0 permanecen en red privada. El despliegue se reproduce manualmente con ECR y ECS. CI/CD automático queda pendiente.

## Verificación de la entrega

| Comprobación del 30/11/2026 | Resultado |
| --- | --- |
| [Raíz Andina](https://raiz-andina.com) y [vista de Pages](https://raiz-andina-33q.pages.dev) | HTTP 200. El JavaScript público consultado referencia la API definitiva e incluye los marcadores de los cambios responsive. |
| DNS y TLS de la API | El DNS público devuelve un CNAME de CloudFront y el certificado HTTPS valida para el dominio de API. AWS confirmó la distribución desplegada, HTTPS obligatorio y origen VPC hacia el ALB interno. |
| [Readiness](https://api.raiz-andina.com/api/health/ready) y [liveness](https://api.raiz-andina.com/api/health/live) | HTTP 200 y `status: ok`. Los campos públicos no incluyen el nombre de la base. |
| [Lectura de sedes](https://api.raiz-andina.com/api/sedes) | HTTP 200. Readiness también admite el origen público en CORS. |
| Servicios ECS y ALB, consulta de solo lectura | Web `:4` 2/2, worker `:4` 1/1 y scheduler `:3` 1/1. Los tres despliegues estaban completados. Ambos targets de tipo IP estaban saludables. Autoescalado web de 2 a 10. |
| Datos y artefacto, consulta de solo lectura | RDS MySQL 8.4.13 privado y ElastiCache Valkey 9.0.0 (`cache.t4g.small`). Los tres servicios ejecutan Linux ARM64 con el digest de la [imagen verificada en ECR](despliegue-aws-20261129.md#1-imagen). |
| Mercado Pago Sandbox | Pago aprobado en la prueba local registrada. En ECS, web y worker tienen la referencia al token de Mercado Pago y el webhook sigue sin configurar. La verificación del 30/11 no ejecutó un pago en AWS. |

## Evidencias técnicas

| Evidencia | Resultado |
| --- | --- |
| [Modelo C4](../../../arquitectura/c4-despliegue.md) | Contexto con cinco roles, contenedores y despliegue en AWS. |
| [Arquitectura SDD](../../../../.kiro/specs/architecture.md) | Decisión de despliegue, límites y trazabilidad C4. |
| [Guía de despliegue](../../../despliegue.md) | Red y TLS, afinidad Socket.IO, escalado, CD, migración, reversión y matriz de adaptación. |
| [Resultados de carga locales](../../carga/RESUMEN.md) | Línea base de 2000 usuarios virtuales, 568 339 solicitudes, cero errores registrados y p95 global de 7400 ms. La capacidad objetivo en AWS sigue pendiente. |
| [Cierre técnico de la Actividad 2](../actividad-2/RESUMEN.md) | Evidencia previa de regresión, Docker y seguridad. |

La ampliación de capacidad a 2000 usuarios concurrentes en AWS, la entrega de eventos entre tareas web y el cierre de la deriva del ingreso al ALB siguen pendientes. [Riesgos y condiciones de validación](../../../despliegue.md#8-riesgos-y-validaciones-antes-de-producción)

## Diagramas para exposición

Las tres láminas Draw.io y sus exportaciones se publican en el [índice de diagramas](../../../arquitectura/c4-despliegue.md). Las exportaciones Mermaid de esta carpeta corresponden a la revisión histórica. Draw.io Desktop 32.7.4 exportó los SVG y Chromium generó los PNG de 3840 × 2160. Las tres láminas actualizadas se revisaron visualmente.


La [revisión de imagen](seguridad-imagen.md) clasifica los hallazgos Debian por alcance y condiciones de exposición.

La actualización Debian corrigió CVE-2026-124851 y los dos pares de CVE-2026-135901. Los escaneos detectaron 53 altos en AMD64 y 53 en ARM64. Se construyeron y verificaron ambas imágenes con pruebas de humo aisladas. La validación en ECS y la prueba de carga siguen pendientes.

La [adaptación posterior a PC3](pc3-adaptacion-aws.md) registra la corrección Alembic para MySQL 8.4, los ensayos dirigidos, los cambios pendientes en CI/CD y el hallazgo de ECR.

El [pago de prueba en el sandbox de Mercado Pago](pago-sandbox-mercadopago.md) se verificó en local el 29/11/2026. La configuración de AWS se documenta en el [procedimiento Sandbox](../../../despliegue-sandbox.md).

El [despliegue de la imagen corregida, las pruebas de seguridad y la deriva de infraestructura](despliegue-aws-20261129.md) se registraron el 29/11/2026. El acceso de aquella prueba estaba restringido. La verificación del 30/11 documenta la entrada pública posterior.

## Exposición de cinco minutos

1. **0:00–1:00.** Abrir la aplicación pública y mostrar carta y sedes.
2. **1:00–3:00.** Mostrar contexto y contenedores. Explicar la SPA React, la API Flask y por qué RQ separa el worker y el scheduler.
3. **3:00–5:00.** Mostrar la lámina física y seguir el flujo Pages → navegador → CloudFront → ALB interno → ECS. Abrir readiness y cerrar con ECR por digest, la migración independiente y la diferencia entre capacidad local y capacidad pendiente en AWS.
