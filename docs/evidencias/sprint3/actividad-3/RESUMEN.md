# Sprint 3 · Actividad 3 · Arquitectura de despliegue

**Estado al 29/11/2026. Diseño documentado en `sprint3/despliegue`.** La topología objetivo usa AWS ECS Fargate ARM64, RDS MySQL 8.4 LTS, ElastiCache Valkey 9.0 en `cache.t4g.small`, ALB y Application Auto Scaling de 2 a 10 tareas web en `us-east-2`. Cloudflare Pages y DNS, RQ y las integraciones se mantienen. GitHub Actions orquesta AWS CodeBuild y promueve imágenes desde Amazon ECR.

| Evidencia | Resultado |
| --- | --- |
| [Modelo C4](../../../arquitectura/c4-despliegue.md) | Contexto con cinco roles, contenedores y despliegue en AWS. |
| [Arquitectura SDD](../../../../.kiro/specs/architecture.md) | Decisión de despliegue, límites y trazabilidad C4 actualizados. |
| [Guía de despliegue](../../../despliegue.md) | Red y TLS, afinidad Socket.IO, escalado, CD, migración, reversión y matriz de adaptación. |
| [Resultados de carga locales](../../carga/RESUMEN.md) | Línea base de 2000 usuarios virtuales, 568 339 solicitudes, cero errores registrados y p95 global de 7400 ms. La capacidad objetivo en AWS sigue pendiente. |
| [Cierre técnico de la Actividad 2](../actividad-2/RESUMEN.md) | Evidencia previa de regresión, Docker y seguridad. |

La actividad incluye revisión documental y validaciones locales. La provisión, las pruebas AWS y los cambios en workflows quedan pendientes. El equipo consulta en paralelo la elegibilidad de AWS Free y los USD 100 de crédito informados. Faltan sus resultados para elegir tamaños, cuotas, salida de red y presupuesto. Los riesgos operativos y sus condiciones de validación están en la [guía](../../../despliegue.md#8-riesgos-y-validaciones-antes-de-producción).

## Diagramas para exposición

Las tres láminas Draw.io y sus exportaciones se publican en el [índice de diagramas](../../../arquitectura/c4-despliegue.md). Las exportaciones Mermaid de esta carpeta corresponden a la revisión histórica. Draw.io Desktop 32.7.4 exportó los SVG con texto vectorial y Chromium generó los PNG de 3840 × 2160. Las tres láminas se inspeccionaron a pantalla completa y en vista reducida. La comprobación de rótulos no detectó superposición ni salidas del lienzo.


La [revisión de imagen](seguridad-imagen.md) clasifica los hallazgos Debian por alcance y condiciones de exposición.

La actualización Debian corrigió CVE-2026-124851 y los dos pares de CVE-2026-135901. Los escaneos detectaron 53 altos en AMD64 y 53 en ARM64. Se construyeron y verificaron ambas imágenes con pruebas de humo aisladas. La validación en ECS y la prueba de carga siguen pendientes.

La [adaptación posterior a PC3](pc3-adaptacion-aws.md) registra la corrección Alembic para MySQL 8.4, los ensayos dirigidos, los cambios pendientes en CI/CD y el hallazgo de ECR.

El [pago de prueba en el sandbox de Mercado Pago](pago-sandbox-mercadopago.md) se verificó en local el 29/11/2026. La activación en AWS sigue el [plan del siguiente despliegue](../../../despliegue-sandbox.md).

El [despliegue de la imagen corregida, las pruebas de seguridad y la deriva de infraestructura](despliegue-aws-20261129.md) se registraron el 29/11/2026. La entrada no se abrió al público.
