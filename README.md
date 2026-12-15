<div align="center">

<img src="frontend/public/brand/logo-116.png" alt="Logo de Raíz Andina" width="104" height="104">

# RAÍZ ANDINA

### Sistema Integral de Gestión Gastronómica Multisede

**Universidad Nacional de San Cristóbal de Huamanga**<br>
Escuela Profesional de Ingeniería de Sistemas<br>
IS-488 Arquitectura de Software · Ayacucho, Perú · 2026

![Entrega](https://img.shields.io/badge/Entrega-Proyecto_Final-C76B42?style=for-the-badge)
![Arquitectura](https://img.shields.io/badge/Arquitectura-Monolito_modular_%2B_Clean-795548?style=for-the-badge)
[![Web](https://img.shields.io/badge/Web-raiz--andina.com-2E7D32?style=for-the-badge)](https://raiz-andina.com)

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-000000?style=flat-square&logo=flask&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?style=flat-square&logo=react&logoColor=61DAFB)
![Vite](https://img.shields.io/badge/Vite-646CFF?style=flat-square&logo=vite&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-4479A1?style=flat-square&logo=mysql&logoColor=white)
![Valkey](https://img.shields.io/badge/Valkey-ElastiCache-6C4AB6?style=flat-square)
![Socket.IO](https://img.shields.io/badge/Socket.IO-010101?style=flat-square&logo=socketdotio&logoColor=white)
![AWS](https://img.shields.io/badge/AWS-ECS_Fargate-FF9900?style=flat-square)
![Cloudflare Pages](https://img.shields.io/badge/Cloudflare_Pages-F38020?style=flat-square&logo=cloudflare&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-2088FF?style=flat-square&logo=githubactions&logoColor=white)

</div>

## Enlaces del proyecto

| Recurso | Enlace |
|:---|:---|
| **Web desplegada** | [**https://raiz-andina.com**](https://raiz-andina.com) |
| **Repositorio** | https://github.com/Taquiri05/raiz-andina |
| **Código final desplegado** | [Rama `sprint3/despliegue`](https://github.com/Taquiri05/raiz-andina/tree/sprint3/despliegue) |
| **Contrato de la API** | [OpenAPI](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/openapi/openapi.json) |

| Concepto | Información |
|:---|:---|
| Docente | Ing. Richard Zapata Casaverde |
| Autor | Jhonatan Conde Taquiri |
| Curso | IS-488 Arquitectura de Software |
| Metodología | Scrum adaptado y Spec-Driven Development (SDD) |
| Entrega | Proyecto Final |

## Criterios de evaluación

| N.º | Criterio | Cómo se desarrolla en el proyecto | Detalle |
|:---:|:---|:---|:---:|
| 1 | Identificación del problema y requerimientos | Problema, actores, alcance y requisitos funcionales y no funcionales | [Ver](#1-problema-y-requerimientos) |
| 2 | Análisis y diseño | Historias de usuario, reglas de negocio, modelo de datos y escenarios de calidad | [Ver](#2-análisis-y-diseño) |
| 3 | Arquitectura de alto y bajo nivel | Modelo C4, vista de despliegue, Clean Architecture y patrones | [Ver](#3-arquitectura-de-alto-y-bajo-nivel) |
| 4 | Desarrollo basado en SDD | Trazabilidad desde el requisito hasta la prueba | [Ver](#4-desarrollo-basado-en-sdd) |
| 5 | Pruebas unitarias y de integración | 2634 pruebas Pytest y 194 pruebas Jest aprobadas | [Ver](#5-y-6-pruebas-automatizadas) |
| 6 | Pruebas End to End | 171 pruebas Playwright aprobadas | [Ver](#5-y-6-pruebas-automatizadas) |
| 7 | Interfaz y experiencia de usuario | Interfaz propia para cada rol y diseño responsive | [Ver](#7-interfaz-y-experiencia-de-usuario) |
| 8 | Escalabilidad del frontend y backend | CDN, balanceador y ECS Fargate con Auto Scaling de 2 a 10 réplicas | [Ver](#8-escalabilidad-del-frontend-y-backend) |
| 9 | Escalabilidad de la base de datos | Amazon RDS MySQL, desacoplado y de capacidad ampliable | [Ver](#9-escalabilidad-de-la-base-de-datos) |
| 10 | Dominio, DNS y CDN | raiz-andina.com con Cloudflare y CloudFront | [Ver](#10-dominio-dns-y-cdn) |
| 11 | Caché | ElastiCache Valkey y 99,95 % de aciertos en la medición local | [Ver](#11-caché) |
| 12 | CI/CD | GitHub Actions, ECR, ECS y Cloudflare Pages | [Ver](#12-integración-y-despliegue-continuo) |
| 13 | Pruebas de carga con k6 | 250 usuarios virtuales y 244,62 solicitudes/s | [Ver](#13-pruebas-de-carga) |
| 14 | Código fuente y base de datos en GitHub | Código, migraciones Alembic y contrato OpenAPI versionados | [Ver](#14-código-fuente-y-base-de-datos-en-github) |
| 15 | Informe final | Documento entregado aparte | [Ver](#15-y-16-informe-presentación-y-video) |
| 16 | Presentación y dominio del tema | Presentación y video entregados aparte | [Ver](#15-y-16-informe-presentación-y-video) |

---

## 1. Problema y requerimientos

**Problema.** Raíz Andina es una cadena de restaurantes con tres sedes en Ayacucho. Necesita vender, cobrar y atender a sus clientes con un sistema único, sin que las horas de mayor demanda desborden la operación de sala, cocina y administración.

**Solución.** Una plataforma web que integra carta, pedidos, reservas, atención en mesa, cocina, pagos, inventario con kardex, fidelización y administración por sede y global, con comunicación en tiempo real y acceso por rol.

| Tipo de requerimiento | Ejemplos |
|:---|:---|
| **Funcionales** | Pedidos para recojo o delivery, pago en línea, tablero de cocina, reservas con lista de espera, cuentas de mesa, control de stock y reportes |
| **No funcionales** | Rendimiento, escalabilidad, disponibilidad, seguridad, integridad, usabilidad y mantenibilidad |
| **Reglas de negocio** | Un pedido en línea llega a cocina solo con el pago confirmado. Cada administrador accede únicamente a los datos de su sede |

[Requisitos completos](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/requirements.md) · [Especificación general](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/especificaciones-raiz-andina.md)

## 2. Análisis y diseño

| Artefacto | Contenido |
|:---|:---|
| [Historias de usuario](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/user-stories.md) | 58 historias con criterios de aceptación, organizadas por módulo |
| [Modelo de datos](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/database.md) | Entidades, relaciones, restricciones e índices |
| [Escenarios de calidad](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/quality-scenarios.md) | 25 escenarios con estímulo, respuesta, medida y táctica |
| [Sistema de diseño](docs/diseno/sistema-de-diseno.md) | Lineamientos visuales de la interfaz |
| [Prototipo](docs/prototipo/README.md) | Prototipo interactivo previo a la implementación |

## 3. Arquitectura de alto y bajo nivel

### Alto nivel

El backend es un **monolito modular**: una sola aplicación desplegable, dividida en módulos de negocio con límites explícitos. Se comunica con la SPA de React mediante una **API REST** y **Socket.IO**.

| C4 · Contexto | C4 · Contenedores |
|:---:|:---:|
| [![Diagrama de contexto](https://raw.githubusercontent.com/Taquiri05/raiz-andina/sprint3/despliegue/docs/arquitectura/diagramas/c4-contexto.png)](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/arquitectura/diagramas/c4-contexto.png) | [![Diagrama de contenedores](https://raw.githubusercontent.com/Taquiri05/raiz-andina/sprint3/despliegue/docs/arquitectura/diagramas/c4-contenedores.png)](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/arquitectura/diagramas/c4-contenedores.png) |

**Despliegue**

```text
FRONTEND
  Usuario ──► Cloudflare (DNS y CDN) ──► Cloudflare Pages ──► raiz-andina.com

BACKEND
  SPA ──► CloudFront ──► ALB interno ──► ECS Fargate (API Flask + Socket.IO)
                                              │
                     ┌────────────────────────┼────────────────────────┐
                     ▼                        ▼                        ▼
              Amazon RDS MySQL       ElastiCache Valkey       Cloudinary, Mercado
                                              ▲               Pago y otros servicios
                                              │
                                 Worker RQ y Scheduler (ECS)
```

[![Despliegue físico en AWS y Cloudflare](https://raw.githubusercontent.com/Taquiri05/raiz-andina/sprint3/despliegue/docs/arquitectura/diagramas/despliegue-aws.png)](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/arquitectura/diagramas/despliegue-aws.png)

| Servicio | Uso |
|:---|:---|
| **ECS Fargate** | API, worker y scheduler como servicios independientes |
| **ECR** | Almacenamiento y escaneo de las imágenes Docker |
| **Parameter Store** | Parámetros y secretos de las tareas de ECS |
| **CloudWatch** | Registros y métricas |
| **Cloudinary** | Imágenes de productos y portadas |
| **Mercado Pago** | Pagos en línea en modo Sandbox, sin dinero real |

### Bajo nivel

Cada módulo aplica **Clean Architecture** y **Ports and Adapters**. Las dependencias apuntan hacia el dominio, y las pruebas de arquitectura lo comprueban en cada ejecución de CI.

```text
backend/app/modules/<módulo>/

  presentation ──► application ──► domain
                        ▲
                        │ implementa los puertos
                  infrastructure
```

| Capa | Responsabilidad |
|:---|:---|
| **Domain** | Entidades y reglas de negocio, sin dependencias de frameworks |
| **Application** | Casos de uso y puertos que necesitan |
| **Infrastructure** | Adaptadores de persistencia y de servicios externos |
| **Presentation** | Endpoints REST, eventos Socket.IO y validación de entrada |

| Decisión | Aplicación |
|:---|:---|
| **Backend stateless** | Autenticación con JWT y estado compartido en MySQL y Valkey, lo que permite varias réplicas |
| **Repository y Unit of Work** | Persistencia separada del dominio y escrituras transaccionales coordinadas |
| **Eventos tras el commit** | Socket.IO notifica los cambios solo cuando la transacción está confirmada |
| **Worker y Scheduler** | Tareas en segundo plano y periódicas, fuera de la petición HTTP |
| **Circuit Breaker** | Contiene los fallos de Redis y del proveedor del asistente virtual |

[![Componentes del módulo Pagos](https://raw.githubusercontent.com/Taquiri05/raiz-andina/sprint3/despliegue/docs/arquitectura/diagramas/c4-componentes-pagos.png)](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/arquitectura/diagramas/c4-componentes-pagos.png)

[Arquitectura completa](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/architecture.md) · [SOLID y patrones](docs/arquitectura/solid-y-patrones.md) · [Diagramas editables](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/arquitectura/c4-despliegue.md)

## 4. Desarrollo basado en SDD

Toda modificación funcional se registra primero en las especificaciones y después se implementa y se prueba.

```text
Requisito ──► Historia de usuario ──► Arquitectura / Tarea ──► Código ──► Prueba
```

| Requisito | Historia | Arquitectura / Tarea | Código | Prueba |
|:---|:---|:---|:---|:---|
| [RF-RES](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/requirements.md) · Reservar una mesa | [HU-36](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/user-stories.md) | [Reservas](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/tareas-tecnicas.md) | [modules/reservas](backend/app/modules/reservas) | [Integración](backend/tests/integration/test_reservas_routes.py) · [E2E](frontend/e2e/paso18-reservas-sede.spec.js) |
| [RF-PAG](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/requirements.md) · Pagar en línea | [HU-26](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/user-stories.md) | [Pagos y comprobantes](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/tareas-tecnicas.md) | [modules/pagos](https://github.com/Taquiri05/raiz-andina/tree/sprint3/despliegue/backend/app/modules/pagos) | [Integración](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/backend/tests/integration/test_pago_routes.py) · [E2E](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/frontend/e2e/continuar-pago.spec.js) |
| [RF-KDS](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/requirements.md) · Tablero de cocina | [HU-31 y HU-32](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/user-stories.md) | [Cocina / KDS](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/tareas-tecnicas.md) | [modules/cocina](backend/app/modules/cocina) | [Integración](backend/tests/integration/test_cocina_routes.py) · [E2E](frontend/e2e/paso12-kds-cocina.spec.js) |
| [RF-MES](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/requirements.md) · Atención en mesa | [HU-53 a HU-57](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/user-stories.md) | [Atención en mesa](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/tareas-tecnicas.md) | [modules/atencion_mesa](backend/app/modules/atencion_mesa) | [Integración](backend/tests/integration/test_atencion_mesa.py) · [E2E](frontend/e2e/paso20-atencion-mesa.spec.js) |
| [RF-INV](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/requirements.md) · Descuento de stock | [HU-45](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/user-stories.md) | [Inventario](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/tareas-tecnicas.md) | [modules/inventario](backend/app/modules/inventario) | [Integración](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/backend/tests/integration/test_inventario_pagos.py) |

[Matriz completa de tareas, historias y pruebas](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.kiro/specs/tareas-tecnicas.md)

## 5 y 6. Pruebas automatizadas

| Nivel | Herramienta | Resultado final | Fecha | Evidencia |
|:---|:---|:---|:---:|:---:|
| Unitarias, integración y arquitectura del backend | **Pytest** | **2634 aprobadas**, 0 fallidas | 09/12/2026 | [Informe](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/evidencias/chatbot-cierre-2026-12-09/RESUMEN.md) |
| Unitarias y de componentes del frontend | **Jest** | **194 aprobadas** en **21 suites**, 0 fallidas | 09/12/2026 | [Informe](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/evidencias/chatbot-cierre-2026-12-09/RESUMEN.md) |
| End to End en navegador | **Playwright** | **171 aprobadas** y 1 omitida, de 172 seleccionadas | 29/11/2026 | [Informe](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/evidencias/sprint3/actividad-2/08-validacion-final.md) |

- **Alcance E2E.** Recorre los cinco roles, la comunicación en tiempo real, la accesibilidad y la vista móvil. La prueba omitida sube una imagen a Cloudinary y requiere una cuenta externa. Los tres casos contra el Sandbox real de Mercado Pago quedan fuera de esta selección y tienen un flujo propio.
- **Cobertura del backend.** 94,96 % de líneas en la medición del 24/11/2026. [Informe de cobertura](docs/evidencias/cobertura-backend/RESUMEN.md)
- **Ejecución en CI.** Las tres suites se ejecutan también en GitHub Actions. [Ejecución aprobada del 12/12/2026](https://github.com/Taquiri05/raiz-andina/actions/runs/48951311206)

## 7. Interfaz y experiencia de usuario

[![Página principal de Raíz Andina](https://raw.githubusercontent.com/Taquiri05/raiz-andina/sprint3/despliegue/docs/evidencias/sprint3/galeria/portada.webp)](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/evidencias/sprint3/galeria/portada.webp)

| Rol | Interfaz |
|:---|:---|
| **Cliente** | Carta por sede, carrito, pedido para recojo o delivery, pago, seguimiento en tiempo real, reservas, lista de espera y puntos. Admite compra y reserva como invitado |
| **Cocina** | Tablero digital (KDS) con pedidos por estado y alertas de demora |
| **Mozo** | Salón, cuentas de mesa, envío a cocina por rondas y cobro presencial |
| **Administrador de sede** | Catálogo, portada, mesas, pedidos, inventario, kardex y reportes de su sede |
| **Superadministrador** | Sedes, cuentas, parámetros, fidelización, auditoría y reportes globales |

| Cocina | Mozo |
|:---:|:---:|
| [![Tablero de cocina](https://raw.githubusercontent.com/Taquiri05/raiz-andina/sprint3/despliegue/docs/evidencias/sprint3/galeria/cocina.webp)](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/evidencias/sprint3/galeria/cocina.webp) | [![Salón y mesas](https://raw.githubusercontent.com/Taquiri05/raiz-andina/sprint3/despliegue/docs/evidencias/sprint3/galeria/mozo.webp)](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/evidencias/sprint3/galeria/mozo.webp) |
| **Administrador de sede** | **Superadministrador** |
| [![Panel de sede](https://raw.githubusercontent.com/Taquiri05/raiz-andina/sprint3/despliegue/docs/evidencias/sprint3/galeria/admin-sede.webp)](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/evidencias/sprint3/galeria/admin-sede.webp) | [![Panel global](https://raw.githubusercontent.com/Taquiri05/raiz-andina/sprint3/despliegue/docs/evidencias/sprint3/galeria/superadmin.webp)](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/evidencias/sprint3/galeria/superadmin.webp) |

- **Responsive.** Revisado en Chromium en **15 anchos de pantalla**, de 320 a 3840 px, con 255 combinaciones de ruta y ancho.
- **Métodos de pago.** En línea, tarjeta y Yape. En el local, efectivo y tarjeta.
- **Asistente virtual.** Responde consultas sobre la carta y las sedes, y recomienda platos. [Alcance](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/chatbot.md)

[Galería completa y validación responsive](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/evidencias/sprint3/galeria/README.md)

## 8. Escalabilidad del frontend y backend

| Capa | Implementación |
|:---|:---|
| **Frontend** | SPA estática en **Cloudflare Pages**, distribuida por su **CDN** e independiente del backend |
| **Balanceo** | **Application Load Balancer** interno, con comprobación de salud de cada réplica |
| **Backend** | API stateless en **ECS Fargate**, con **2 réplicas saludables verificadas** en AWS |
| **Auto Scaling** | Configurado de **2 a 10 réplicas**, con un objetivo de CPU del **60 %** |
| **Procesos de fondo** | Worker y scheduler en servicios separados de la API |
| **Tiempo real** | Valkey comunica los eventos de Socket.IO entre réplicas |

> **Alcance de la medición.** La configuración y la operación con dos réplicas están verificadas en AWS. Las pruebas de carga se realizaron en laboratorio local, y la medición del escalado automático bajo carga en AWS queda como trabajo futuro.

[Configuración de capacidad](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/despliegue.md#5-sondas-observabilidad-y-capacidad) · [Verificación en AWS](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/evidencias/sprint3/actividad-3/RESUMEN.md#verificación-de-la-entrega)

## 9. Escalabilidad de la base de datos

- **Amazon RDS MySQL 8.4**, administrado y en red privada.
- **Desacoplado del backend.** Las réplicas de la API pueden aumentar o reducirse sin mover los datos, y la base puede cambiar de capacidad sin modificar el código.
- **Capacidad ampliable.** RDS permite aumentar la clase de instancia y el almacenamiento.
- **Menor carga de lectura.** Índices compuestos para las consultas frecuentes y caché de la carta en Valkey.

[Índices, análisis de consultas y caché](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/arquitectura/base-de-datos-y-cache.md)

## 10. Dominio, DNS y CDN

| Elemento | Implementación |
|:---|:---|
| **Dominio** | [raiz-andina.com](https://raiz-andina.com) |
| **DNS** | Cloudflare resuelve el dominio principal y el subdominio de la API |
| **CDN del frontend** | Cloudflare Pages, con HTTPS |
| **Entrada de la API** | Amazon CloudFront, con HTTPS y WSS, conectado al ALB interno mediante un origen VPC |

[Configuración del dominio y CloudFront](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/despliegue-cloudfront.md)

## 11. Caché

En producción se usa **Amazon ElastiCache Valkey**, en red privada. En desarrollo y en CI se usa Redis 7, con el mismo protocolo y cliente.

| Uso | Propósito |
|:---|:---|
| **Carta por sede** | Evitar consultas repetidas a MySQL, con expiración e invalidación al editar |
| **Colas RQ** | Coordinar el worker y el scheduler |
| **Socket.IO** | Distribuir eventos entre réplicas |
| **Seguridad** | Revocación de JWT y límites de peticiones |

**Resultado medido: 99,95 % de aciertos** con 500 usuarios virtuales, con **71 180 aciertos y 37 fallos**. Medición de Locust en laboratorio local con Redis. [Informe](docs/evidencias/carga/RESUMEN.md)

Si la caché no está disponible, la carta se lee directamente de MySQL.

## 12. Integración y despliegue continuo

```text
push ──► GitHub Actions (CI): auditoría · Pytest · Jest y build · Playwright
                                   │  rama protegida sprint3/despliegue
                                   ▼
         CD: plan ──► Amazon ECR ──► Amazon ECS Fargate ──► Cloudflare Pages
```

- **CI** en cada `push` y `pull_request`.
- **CD** desde la rama protegida `sprint3/despliegue`, tras aprobar el CI del mismo commit y con autorización de publicación activa. Un plan previo determina qué componentes cambiaron.
- **Controles:** OIDC con AWS, escaneo de la imagen, verificación de salud y reversión ante fallos.

| Evidencia | Resultado |
|:---|:---|
| [Promoción coordinada](https://github.com/Taquiri05/raiz-andina/actions/runs/48944239882) | Backend publicado en ECS y frontend en Cloudflare Pages, con inicio manual |
| [Disparo automático tras un push](https://github.com/Taquiri05/raiz-andina/actions/runs/48951311206) | CI aprobado y plan de despliegue ejecutado para un cambio documental |

[Workflow de CI](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.github/workflows/ci.yml) · [Workflow de CD](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/.github/workflows/cd.yml) · [Evidencia de CI/CD](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/cicd-controlado.md#evidencia-del-criterio-12)

## 13. Pruebas de carga

> Mediciones en **laboratorio local**. Caracterizan el comportamiento del sistema en ese entorno y no equivalen al rendimiento de AWS.

### k6 · Asistente virtual y continuidad del negocio (09/12/2026)

| Ensayo | Resultado |
|:---|:---|
| **Carga con 250 usuarios virtuales** | 6328 solicitudes, **244,62 solicitudes/s**, **p95 de 299,82 ms** y 0 errores inesperados |
| **Continuidad** | **75 de 75 operaciones exitosas** de carta, disponibilidad, reserva, pedido y pago simulado, con 10 usuarios virtuales en el asistente |
| **Protección** | Límite de peticiones activo: 15 turnos de chat atendidos y 6235 respuestas HTTP 429 controladas, según lo previsto |

El p95 corresponde a los turnos atendidos. El ensayo usó dos instancias Flask, SQLite, Redis efímero y un proveedor de chat simulado.

**Estrés complementario.** Con 500 usuarios virtuales se alcanzó el límite de conexiones del equipo local, con 2948 conexiones fallidas. Ese ensayo fijó en 250 usuarios el máximo nivel estable del laboratorio. [Informe de k6](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/evidencias/chatbot-k6-2026-12-09/RESUMEN.md)

### Locust · API (25 y 26/11/2026)

| Usuarios | Workers | Peticiones | Errores | p95 agregado |
|---:|:---:|---:|---:|---:|
| 100 | 1 | 27 206 | 0 | 16 ms |
| 500 | 1 | 154 415 | 0 | 44 ms |
| 1000 | 1 | 394 075 | 0 | 1700 ms |
| 1000 | 4 | 489 108 | 0 | 27 ms |
| 2000 | 1 | 568 339 | 0 | 7400 ms |

Con 2000 usuarios y un solo worker no hubo errores, aunque la latencia aumentó de forma importante. La corrida con cuatro workers fue experimental y no totalmente comparable con la de uno. [Informe de Locust](docs/evidencias/carga/RESUMEN.md)

## 14. Código fuente y base de datos en GitHub

| Elemento | Ubicación |
|:---|:---|
| **Backend** | [backend](https://github.com/Taquiri05/raiz-andina/tree/sprint3/despliegue/backend) |
| **Frontend** | [frontend](https://github.com/Taquiri05/raiz-andina/tree/sprint3/despliegue/frontend) |
| **Base de datos** | [27 migraciones Alembic](https://github.com/Taquiri05/raiz-andina/tree/sprint3/despliegue/backend/migrations/versions), que reconstruyen el esquema, y [datos de demostración](backend/seed.py) |
| **API** | [OpenAPI 3.0](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/openapi/openapi.json), con **149 operaciones REST** en 129 rutas |
| **Pruebas** | [Backend](https://github.com/Taquiri05/raiz-andina/tree/sprint3/despliegue/backend/tests) · [Frontend](https://github.com/Taquiri05/raiz-andina/tree/sprint3/despliegue/frontend/tests) · [E2E](https://github.com/Taquiri05/raiz-andina/tree/sprint3/despliegue/frontend/e2e) · [Carga](loadtests) |
| **Especificaciones** | [.kiro/specs](https://github.com/Taquiri05/raiz-andina/tree/sprint3/despliegue/.kiro/specs) |

## 15 y 16. Informe, presentación y video

| Entregable | Modalidad |
|:---|:---|
| **Informe final** | Se entrega aparte |
| **Presentación** | Se entrega aparte |
| **Video explicativo** | Se entrega aparte |

---

## Stack tecnológico

| Área | Tecnologías |
|:---|:---|
| **Frontend** | React, Vite, Tailwind CSS, Zustand |
| **Backend** | Python, Flask, SQLAlchemy, Alembic, RQ, Socket.IO |
| **Datos** | Amazon RDS MySQL, Amazon ElastiCache Valkey |
| **Infraestructura** | Docker, ECS Fargate, ALB, CloudFront, ECR, CloudWatch, Parameter Store, Cloudflare Pages |
| **Servicios externos** | Cloudinary, Mercado Pago, Groq |
| **Calidad** | Pytest, Jest, Playwright, k6, Locust, GitHub Actions, OpenAPI y Swagger |

## Ejecución local

**Requisitos:** Git y Docker con Docker Compose.

**1. Obtener el código y crear la configuración**

```powershell
git clone --branch sprint3/despliegue https://github.com/Taquiri05/raiz-andina.git
Set-Location raiz-andina
Copy-Item .env.example .env
```

**2. Editar `.env`** y reemplazar los marcadores `<...>` por valores propios de desarrollo.

**3. Iniciar el sistema y cargar los datos de demostración**

```powershell
docker compose -p raiz-andina-compose up --build -d
docker compose -p raiz-andina-compose --profile seed run --rm seed
```

| Servicio | Dirección |
|:---|:---|
| Frontend | http://localhost:5173 |
| API | http://localhost:5000 |
| Swagger UI | http://localhost:5000/apidocs/ |

[Guía de Docker y CI](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/ci-docker.md) · [Guía de despliegue](https://github.com/Taquiri05/raiz-andina/blob/sprint3/despliegue/docs/despliegue.md)

## Trabajo futuro

- Medir en AWS el escalado automático y la ampliación de capacidad de RDS bajo carga.
- Validar en AWS el ciclo completo de pagos Sandbox, incluido el webhook.
- Optimizar la latencia con alta concurrencia.
- Ampliar las pruebas de usabilidad con usuarios reales y la cobertura unitaria del frontend.

## Seguridad de la configuración

Las credenciales se administran mediante variables de entorno y, en AWS, con Parameter Store. El repositorio solo incluye [plantillas con marcadores](.env.example). Los archivos `.env`, los tokens, las claves de AWS y las credenciales de MySQL, Mercado Pago, Cloudinary y JWT no se publican.

---

<div align="center">

**Raíz Andina** · Desarrollado por **Jhonatan Conde Taquiri**

Ingeniería de Sistemas · Universidad Nacional de San Cristóbal de Huamanga · Ayacucho, Perú · 2026

</div>
