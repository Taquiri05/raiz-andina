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
| Especificación de la API | [docs/openapi/openapi.json](docs/openapi/openapi.json) |
| Documentación | [Índice de documentos](#documentación) |

## Índice

- [Información académica](#información-académica)
- [Descripción](#descripción)
- [Funcionalidades por rol](#funcionalidades-por-rol)
- [Arquitectura](#arquitectura)
- [Despliegue e infraestructura](#despliegue-e-infraestructura)
- [Stack tecnológico](#stack-tecnológico)
- [Integración y despliegue continuo](#integración-y-despliegue-continuo)
- [Pruebas](#pruebas)
- [Pruebas de carga](#pruebas-de-carga)
- [Escalabilidad](#escalabilidad)
- [API: OpenAPI y Swagger](#api-openapi-y-swagger)
- [Ejecución local](#ejecución-local)
- [Entregables finales](#entregables-finales)
- [Documentación](#documentación)
- [Limitaciones y trabajo futuro](#limitaciones-y-trabajo-futuro)
- [Seguridad de la configuración](#seguridad-de-la-configuración)

## Información académica

| Concepto | Información |
|:---|:---|
| Universidad | Universidad Nacional de San Cristóbal de Huamanga |
| Escuela profesional | Escuela Profesional de Ingeniería de Sistemas |
| Curso | IS-488 Arquitectura de Software |
| Docente | Ing. Richard Zapata Casaverde |
| Autor | Jhonatan Conde Taquiri |
| Metodología | Scrum adaptado y Spec-Driven Development (SDD) |
| Entrega | Proyecto Final |
| Lugar y año | Ayacucho, Perú · 2026 |

## Descripción

**Raíz Andina** es una plataforma web para la gestión integral de un restaurante con varias sedes. Reúne en un solo sistema la carta, los pedidos, las reservas, la atención en mesa, la cocina, los pagos, el inventario con kardex, la fidelización y la administración por sede y global.

Los cambios de pedidos, cocina y salón se comunican en tiempo real. El acceso se controla por rol, y cada sede opera solo sobre sus propios datos.

[![Página principal de Raíz Andina](docs/evidencias/sprint3/galeria/portada.webp)](docs/evidencias/sprint3/galeria/portada.webp)

<div align="center">

[Ver la galería completa por rol](docs/evidencias/sprint3/galeria/README.md)

</div>

## Funcionalidades por rol

| Rol | Operaciones principales |
|:---|:---|
| **Cliente** | Carta por sede, carrito, pedidos para recojo (takeaway) o delivery, pago en línea, seguimiento en tiempo real, reservas, lista de espera, favoritos, calificaciones y puntos de fidelización. Los visitantes también pueden consultar la carta, pedir y reservar. |
| **Cocina** | Tablero digital (KDS) con los pedidos de la sede, avance de estados y alertas de demora. |
| **Mozo** | Salón y mesas, apertura y cierre de cuentas, envío de pedidos a cocina por rondas y cobro presencial. |
| **Administrador de sede** | Productos, categorías, portada, mesas, pedidos, inventario y kardex, alertas y reportes de su sede. |
| **Superadministrador** | Sedes, cuentas, parámetros, fidelización, auditoría y reportes consolidados. |

**Métodos de pago admitidos**

- **En línea:** tarjeta y Yape, mediante Mercado Pago en modo **Sandbox**.
- **Presencial, registrado por el mozo:** efectivo y tarjeta.

**Asistente virtual.** Un chatbot con Groq responde consultas sobre la carta y las sedes, y recomienda platos con datos públicos del sistema. [Alcance del asistente](docs/chatbot.md)

## Arquitectura

El backend es un **monolito modular**: una sola aplicación desplegable, dividida en módulos de negocio con límites explícitos. No es una arquitectura de microservicios. Cada módulo aplica **Clean Architecture** y **Ports and Adapters**.

```text
backend/app/modules/<módulo>/

  presentation ──► application ──► domain
                        ▲
                        │ implementa los puertos
                  infrastructure
```

| Capa | Responsabilidad |
|:---|:---|
| **Domain** | Entidades y reglas de negocio, sin dependencias de frameworks. |
| **Application** | Casos de uso y contratos (puertos) que necesitan. |
| **Infrastructure** | Adaptadores: persistencia con SQLAlchemy, Mercado Pago y otros servicios. |
| **Presentation** | Endpoints REST, eventos Socket.IO y validación de entrada. |

Las pruebas de arquitectura verifican en cada ejecución de CI que se respeten estas dependencias.

| Elemento | Función |
|:---|:---|
| **API REST** | Contrato entre la SPA de React y el backend. |
| **Backend stateless** | Autenticación con JWT. El estado compartido se guarda en MySQL y Valkey, lo que permite usar varias réplicas. |
| **Socket.IO** | Notifica los cambios después de confirmar la transacción. |
| **Worker (RQ)** | Procesa tareas en segundo plano, fuera de la petición HTTP. |
| **Scheduler** | Programa las tareas periódicas en un proceso independiente. |

| C4 · Contexto | C4 · Contenedores |
|:---:|:---:|
| [![Diagrama de contexto](docs/arquitectura/diagramas/c4-contexto.png)](docs/arquitectura/diagramas/c4-contexto.png) | [![Diagrama de contenedores](docs/arquitectura/diagramas/c4-contenedores.png)](docs/arquitectura/diagramas/c4-contenedores.png) |

[Arquitectura completa](.kiro/specs/architecture.md) · [SOLID y patrones](docs/arquitectura/solid-y-patrones.md) · [Todos los diagramas C4](docs/arquitectura/c4-despliegue.md)

## Despliegue e infraestructura

```text
FRONTEND
  GitHub Actions ──► Cloudflare Pages ──► raiz-andina.com

BACKEND
  Cliente ──► CloudFront ──► ALB interno ──► ECS Fargate (API Flask + Socket.IO)
                                                  │
                         ┌────────────────────────┼────────────────────────┐
                         ▼                        ▼                        ▼
                  Amazon RDS MySQL       ElastiCache Valkey       Servicios externos
                                                  ▲
                                                  │
                                     Worker RQ y Scheduler (ECS)
```

[![Despliegue físico en AWS y Cloudflare](docs/arquitectura/diagramas/despliegue-aws.png)](docs/arquitectura/diagramas/despliegue-aws.png)

| Servicio | Uso en Raíz Andina |
|:---|:---|
| **Cloudflare Pages** | Publica la SPA en el dominio propio, con HTTPS y CDN. |
| **Amazon CloudFront** | Entrada pública HTTPS y WSS de la API. Se conecta al ALB mediante un origen VPC. |
| **Application Load Balancer** | Interno a la VPC. Reparte el tráfico entre las réplicas web y comprueba su salud. |
| **Amazon ECS Fargate** | Ejecuta la API, el worker y el scheduler como servicios separados. |
| **Amazon RDS** | MySQL 8.4 en red privada. Es la fuente de verdad del negocio. |
| **Amazon ElastiCache** | Valkey 9.0 en red privada: caché de la carta, colas RQ, revocación de JWT, límites de peticiones y mensajería de Socket.IO entre réplicas. |
| **Amazon ECR** | Almacena y escanea las imágenes Docker del backend. |
| **AWS Parameter Store** | Entrega parámetros y secretos a las tareas de ECS. |
| **Amazon CloudWatch** | Registros y métricas de los servicios. |
| **Cloudinary** | Imágenes de productos y portadas. |
| **Mercado Pago** | Pagos en línea en modo Sandbox. |

> **Producción y Sandbox.** La aplicación y su infraestructura están publicadas, pero los pagos en línea operan con credenciales de prueba: **no se procesa dinero real**. El pago aprobado que consta en las evidencias se hizo en un entorno local contra el Sandbox de Mercado Pago. [Evidencia del pago](docs/evidencias/sprint3/actividad-3/pago-sandbox-mercadopago.md)

[Guía de despliegue](docs/despliegue.md) · [Dominio y CloudFront](docs/despliegue-cloudfront.md) · [Evidencia en AWS](docs/evidencias/sprint3/actividad-3/RESUMEN.md)

## Stack tecnológico

| Área | Tecnologías |
|:---|:---|
| **Frontend** | React, Vite, Tailwind CSS, Zustand |
| **Backend** | Python, Flask, SQLAlchemy, Alembic, RQ |
| **Datos** | MySQL en Amazon RDS, Valkey en Amazon ElastiCache |
| **Tiempo real** | Socket.IO |
| **Infraestructura** | Docker, ECS Fargate, CloudFront, ALB, ECR, CloudWatch, Parameter Store, Cloudflare Pages |
| **Servicios externos** | Cloudinary, Mercado Pago, Groq |
| **Calidad** | Pytest, Jest, Playwright, k6, Locust, GitHub Actions, OpenAPI y Swagger |

**Redis y Valkey.** En desarrollo local y en CI se usa Redis 7. En producción el servicio es ElastiCache **Valkey**, compatible con el protocolo y el cliente de Redis.

## Integración y despliegue continuo

```text
push ──► CI: auditoría · Pytest · Jest y build · Playwright · guardas de CD
                              │  solo en la rama protegida sprint3/despliegue
                              ▼
         CD: plan ──► ECR ──► ECS Fargate ──► Cloudflare Pages
```

- **CI.** Se ejecuta en cada `push` y `pull_request`. Audita dependencias, ejecuta las pruebas y compila el frontend.
- **CD.** Solo opera desde la rama protegida `sprint3/despliegue`, después de aprobar el CI del mismo commit y con las variables de autorización activas. Los `push` a otras ramas no despliegan.
- **Plan previo.** Determina qué componentes cambiaron. Si no hay cambios de aplicación, conserva la versión publicada.
- **Controles.** Autenticación OIDC con AWS, escaneo de la imagen en ECR, verificación de salud y reversión a la versión anterior si falla la promoción.

| Evidencia | Resultado |
|:---|:---|
| [Primera promoción coordinada](https://github.com/Taquiri05/raiz-andina/actions/runs/48944239882) | Iniciada manualmente. Publicó el backend en ECS y el frontend en Pages. |
| [Disparo automático tras un push](https://github.com/Taquiri05/raiz-andina/actions/runs/48951311206) | CI aprobado y plan ejecutado. No promovió versiones porque el cambio era solo documental. |

[Workflow de CI](.github/workflows/ci.yml) · [Workflow de CD](.github/workflows/cd.yml) · [Operación y reversión](docs/cicd-controlado.md)

## Pruebas

Cada fila es una ejecución distinta, con su propia fecha. Los conteos proceden de corridas locales documentadas.

| Suite | Resultado final verificado | Fecha | Evidencia |
|:---|:---|:---:|:---:|
| **Backend · Pytest** | **2634 aprobadas**, 0 fallidas, 0 omitidas | 09/12/2026 | [Informe](docs/evidencias/chatbot-cierre-2026-12-09/RESUMEN.md) |
| **Frontend · Jest** | **194 aprobadas** en **21 suites**, 0 fallidas | 09/12/2026 | [Informe](docs/evidencias/chatbot-cierre-2026-12-09/RESUMEN.md) |
| **E2E · Playwright** | 172 seleccionadas: **171 aprobadas**, 0 fallidas, **1 omitida** | 29/11/2026 | [Informe](docs/evidencias/sprint3/actividad-2/08-validacion-final.md) |

- **Playwright.** La prueba omitida sube una imagen a Cloudinary y necesita una cuenta externa. La selección excluye los tres casos `@mp`, que dependen del Sandbox de Mercado Pago.
- **GitHub Actions.** Pytest, Jest y Playwright también se ejecutan en CI, con MySQL y Redis efímeros para los E2E. [Ejecución aprobada del 12/12/2026](https://github.com/Taquiri05/raiz-andina/actions/runs/48951311206)

**Cobertura: mediciones históricas, anteriores a los resultados finales**

| Suite | Líneas | Ramas | Medición |
|:---|---:|---:|:---|
| [Backend](docs/evidencias/cobertura-backend/RESUMEN.md) | 94,96 % | 87,81 % | 24/11/2026, 1857 pruebas aprobadas |
| [Frontend](docs/evidencias/sprint3/actividad-2/08-validacion-final.md) | 24,00 % | 23,11 % | 29/11/2026, 190 pruebas aprobadas |

**Escenarios de calidad.** El proyecto define 25 escenarios con su estado de cumplimiento, incluidos los parciales y pendientes. Entre los verificados en local están la entrega en tiempo real (1000 de 1000 eventos, p95 de 73,27 ms) y las reservas simultáneas (una reserva creada y nueve conflictos controlados). [Escenarios](.kiro/specs/quality-scenarios.md) · [Resultados](docs/evidencias/escenarios/RESUMEN.md)

## Pruebas de carga

> Todas las mediciones se hicieron en un **laboratorio local**, en una laptop. No representan el rendimiento de AWS en producción.

### k6 · Asistente virtual (09/12/2026)

Dos instancias Flask, SQLite, Redis efímero, **Groq simulado** y pagos simulados.

| Ensayo | Resultado |
|:---|:---|
| **250 usuarios virtuales** | 6328 solicitudes, **244,62 solicitudes/s**, p95 de **299,82 ms** en los turnos admitidos y 0 errores inesperados |
| **Continuidad del negocio** | **75 de 75** operaciones exitosas de carta, disponibilidad, reserva, pedido y pago simulado, con 10 usuarios virtuales en el chatbot |
| **500 usuarios virtuales** | No superado: 2948 fallos de conexión en el equipo local |

El ensayo de 250 usuarios comprueba sobre todo la **protección por límite de peticiones**: se admitieron 15 turnos de chat y 6235 recibieron el rechazo controlado HTTP 429 previsto. El p95 corresponde solo a esos 15 turnos. [Informe de k6](docs/evidencias/chatbot-k6-2026-12-09/RESUMEN.md)

### Locust · API (25 y 26/11/2026)

| Usuarios | Configuración | Peticiones | Errores | p95 agregado |
|---:|:---:|---:|---:|---:|
| 100 | A | 27 206 | 0 | 16 ms |
| 500 | A | 154 415 | 0 | 44 ms |
| 1000 | A | 394 075 | 0 | 1700 ms |
| 1000 | B | 489 108 | 0 | 27 ms |
| 2000 | A | 568 339 | 0 | **7400 ms** |

**A:** un worker de Gunicorn con ocho hilos. **B:** cuatro workers con ocho hilos, solo experimental. La comparación entre A y B no fue completamente controlada.

> **Degradación con 2000 usuarios.** No se registraron errores, pero el p95 llegó a 7,4 s y el caudal se estancó cerca de 340 peticiones por segundo. [Informe de Locust](docs/evidencias/carga/RESUMEN.md)

## Escalabilidad

| Componente | Configuración | Resultado experimental |
|:---|:---|:---|
| **API en ECS** | Escalamiento horizontal **configurado**: mínimo 2 y máximo 10 réplicas, con objetivo de CPU del 60 % | Operación verificada con 2 réplicas saludables. **No se ha observado un escalamiento automático real.** |
| **Amazon RDS** | Permite cambiar la clase de instancia y ampliar el almacenamiento | No se ha ejecutado ni medido un cambio de capacidad. |
| **Frontend** | Archivos estáticos servidos desde la CDN de Cloudflare | No se ha medido su capacidad concurrente. |

[Configuración de capacidad](docs/despliegue.md#5-sondas-observabilidad-y-capacidad) · [Operación verificada en AWS](docs/evidencias/sprint3/actividad-3/RESUMEN.md#verificación-de-la-entrega)

## API: OpenAPI y Swagger

La especificación OpenAPI 3.0 documenta **149 operaciones REST** en 129 rutas.

- **Contrato versionado:** [docs/openapi/openapi.json](docs/openapi/openapi.json)
- **Swagger UI:** `http://localhost:5000/apidocs/` en desarrollo. En producción está deshabilitado por defecto.

## Ejecución local

**Requisitos:** Git y Docker con Docker Compose. Compose levanta MySQL, Redis, las migraciones, la API, el worker, el scheduler y el frontend.

**1. Obtener el código y crear la configuración**

```powershell
git clone --branch sprint3/despliegue https://github.com/Taquiri05/raiz-andina.git
Set-Location raiz-andina
Copy-Item .env.example .env
```

**2. Editar `.env`** y reemplazar todos los marcadores `<...>` por valores propios de desarrollo.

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

**Ejecución de las pruebas**, con Python 3.13, Node.js 24 y las dependencias instaladas:

| Suite | Carpeta | Comando |
|:---|:---|:---|
| Pytest | `backend` | `python -m pytest` |
| Jest | `frontend` | `npm test` |
| Build | `frontend` | `npm run build` |

Playwright reinicia su base de datos de pruebas, por lo que requiere una configuración aislada. [Guía de E2E](docs/pruebas-e2e-vigiladas.md) · [Guía de Docker y CI](docs/ci-docker.md)

## Entregables finales

| Entregable | Ubicación |
|:---|:---|
| Código fuente | [backend](backend) · [frontend](frontend) |
| Documentación arquitectónica | [docs/arquitectura](docs/arquitectura) |
| Especificaciones SDD | [.kiro/specs](.kiro/specs) |
| OpenAPI y Swagger | [docs/openapi](docs/openapi) |
| Pruebas automatizadas | [backend/tests](backend/tests) · [frontend/tests](frontend/tests) · [frontend/e2e](frontend/e2e) · [loadtests](loadtests) |
| Evidencias de atributos de calidad | [docs/evidencias](docs/evidencias) |
| Despliegue | [raiz-andina.com](https://raiz-andina.com) · [.github/workflows](.github/workflows) |
| Informe final, presentación y video explicativo | Se entregan por separado |

## Documentación

| Documento | Contenido |
|:---|:---|
| [Especificación general](.kiro/specs/especificaciones-raiz-andina.md) | Visión completa del sistema |
| [Requisitos](.kiro/specs/requirements.md) · [Historias de usuario](.kiro/specs/user-stories.md) | Alcance funcional y criterios de aceptación |
| [Arquitectura](.kiro/specs/architecture.md) | Decisiones y diseño arquitectónico |
| [Base de datos](.kiro/specs/database.md) · [Persistencia y caché](docs/arquitectura/base-de-datos-y-cache.md) | Modelo de datos, índices y caché |
| [Escenarios de calidad](.kiro/specs/quality-scenarios.md) | Atributos, medidas y estado |
| [Diagramas C4](docs/arquitectura/c4-despliegue.md) | Contexto, contenedores, componentes y despliegue |
| [Despliegue](docs/despliegue.md) · [CI/CD](docs/cicd-controlado.md) | Infraestructura, publicación y reversión |
| [Matriz de criterios de evaluación](docs/evidencias/chatbot-cierre-2026-12-09/CRITERIOS-ZAPATA.md) | Evidencia y estado de cada criterio |

## Limitaciones y trabajo futuro

- Validar el escalamiento automático de ECS y la capacidad de RDS bajo carga en AWS.
- Realizar pruebas de carga controladas en un entorno equivalente a producción.
- Reducir la latencia con alta concurrencia, donde Locust mostró degradación.
- Verificar en AWS la entrega de un mismo evento entre réplicas y la recuperación ante la caída de una de ellas.
- Completar en AWS la validación de pagos Sandbox, incluido el webhook de Mercado Pago.
- Ampliar las pruebas de usabilidad con usuarios reales.
- Aumentar la cobertura de las pruebas unitarias del frontend.
- Ampliar la observabilidad con alertas y seguimiento de errores.

## Seguridad de la configuración

Las credenciales se administran mediante variables de entorno y, en AWS, con Parameter Store. El repositorio solo incluye plantillas con marcadores: [raíz](.env.example), [backend](backend/.env.example) y [frontend](frontend/.env.example).

**Nunca se deben publicar:**

- archivos `.env`;
- tokens y claves de AWS o Cloudflare;
- credenciales de MySQL;
- credenciales de Mercado Pago, Cloudinary o Groq;
- secretos de JWT.

---

<div align="center">

**Raíz Andina** · Desarrollado por **Jhonatan Conde Taquiri**

Ingeniería de Sistemas · Universidad Nacional de San Cristóbal de Huamanga · Ayacucho, Perú · 2026

</div>
