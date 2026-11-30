<div align="center">

# RAÍZ ANDINA

### Sistema Integral de Pedidos y Gestión Multisede

**Tecnología, arquitectura y gestión gastronómica**

Ayacucho, Perú

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-000000?style=for-the-badge&logo=flask&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![Vite](https://img.shields.io/badge/Vite-646CFF?style=for-the-badge&logo=vite&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-4479A1?style=for-the-badge&logo=mysql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DC382D?style=for-the-badge&logo=redis&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![Tailwind](https://img.shields.io/badge/Tailwind_CSS-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=white)

![Architecture](https://img.shields.io/badge/Architecture-Clean_Architecture-795548?style=flat-square)
![Methodology](https://img.shields.io/badge/Methodology-Scrum_%2B_SDD-795548?style=flat-square)
![Sprint](https://img.shields.io/badge/Entrega-Sprint_2-C76B42?style=flat-square)

---

**Universidad Nacional de San Cristóbal de Huamanga**

Escuela Profesional de Ingeniería de Sistemas

IS-488 Arquitectura de Software | 2026

</div>

---

## Índice

- [Información académica](#información-académica)
- [Descripción del proyecto](#descripción-del-proyecto)
- [Objetivos](#objetivos)
- [Arquitectura de software](#arquitectura-de-software)
- [Stack tecnológico](#stack-tecnológico)
- [Funcionalidades](#funcionalidades)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Metodología de desarrollo](#metodología-de-desarrollo)
- [Instalación y ejecución](#instalación-y-ejecución)
- [Documentación de la API](#documentación-de-la-api)
- [Pruebas automatizadas](#pruebas-automatizadas)
- [Atributos de calidad](#atributos-de-calidad)
- [Entregables del Sprint 2](#entregables-del-sprint-2)
- [Documentación y evidencias](#documentación-y-evidencias)
- [Limitaciones y trabajo futuro](#limitaciones-y-trabajo-futuro)

---

## Información académica

| Concepto | Información |
|:---|:---|
| Universidad | Universidad Nacional de San Cristóbal de Huamanga |
| Escuela profesional | Ingeniería de Sistemas |
| Curso | IS-488 Arquitectura de Software |
| Docente | Ing. Lizbeth Jaico Quispe |
| Autor | Jhonatan Conde Taquiri |
| Metodología | Scrum + Spec-Driven Development |
| Entrega | Sprint 2 |
| Año académico | 2026 |

## Descripción del proyecto

**Raíz Andina** es un sistema web integral diseñado para digitalizar y centralizar los procesos operativos y administrativos de una cadena de restaurantes con tres sedes en Ayacucho.

La plataforma integra la gestión de pedidos, pagos, reservas, inventario, atención en mesa, fidelización y administración multisede, mediante una arquitectura modular orientada a la mantenibilidad y consistencia de las operaciones.

El sistema incorpora comunicación en tiempo real, control de acceso basado en roles, almacenamiento de imágenes en la nube y mecanismos de protección ante operaciones concurrentes.

## Objetivos

- Digitalizar los procesos de atención gastronómica.
- Centralizar la gestión administrativa de múltiples sedes.
- Facilitar la creación y el seguimiento de pedidos.
- Mantener la integridad de las transacciones concurrentes.
- Implementar una arquitectura modular y mantenible.
- Validar experimentalmente los atributos de calidad.

---

## Arquitectura de software

El sistema implementa un **monolito modular basado en Clean Architecture**, separando las reglas de negocio de los detalles tecnológicos y de infraestructura.

### Vista general

<div align="center">

| Capa | Componentes |
|:---:|:---|
| Presentación del cliente | React · Vite · Tailwind CSS |
| Comunicación | REST API · Socket.IO |
| Backend | Flask · Clean Architecture |
| Persistencia | MySQL · SQLAlchemy |
| Servicios transversales | Redis · JWT · Worker |
| Servicios externos | Mercado Pago · Cloudinary |

</div>

### Capas arquitectónicas

    PRESENTATION
         |
         v
    APPLICATION
         |
         v
       DOMAIN

    INFRASTRUCTURE
         |
         +---- Implementa los contratos del dominio

| Capa | Responsabilidad |
|:---|:---|
| Domain | Entidades, contratos y reglas de negocio. |
| Application | Casos de uso y coordinación de operaciones. |
| Infrastructure | Persistencia y adaptadores de servicios externos. |
| Presentation | Endpoints REST y comunicación con los clientes. |

### Principios y patrones de diseño

| Patrón o principio | Propósito |
|:---|:---|
| SOLID | Mejorar la organización y mantenibilidad. |
| Repository | Separar el acceso a datos del dominio. |
| Unit of Work | Coordinar operaciones transaccionales. |
| Ports and Adapters | Desacoplar servicios externos. |
| Domain Events | Reducir el acoplamiento entre módulos. |
| Circuit Breaker | Limitar el impacto de fallos de Redis. |
| Inversión de dependencias | Proteger las reglas de negocio de detalles tecnológicos. |

El grado de aplicación y las limitaciones de estos principios se encuentran documentados en las especificaciones arquitectónicas.

**Documentación:** [Arquitectura del sistema](.kiro/specs/architecture.md) · [SOLID y patrones](docs/arquitectura/solid-y-patrones.md)

---

## Stack tecnológico

### Backend

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-000000?style=flat-square&logo=flask&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-D71F00?style=flat-square&logo=sqlalchemy&logoColor=white)

### Frontend

![React](https://img.shields.io/badge/React-20232A?style=flat-square&logo=react)
![Vite](https://img.shields.io/badge/Vite-646CFF?style=flat-square&logo=vite&logoColor=white)
![Tailwind](https://img.shields.io/badge/Tailwind_CSS-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)
![Zustand](https://img.shields.io/badge/Zustand-795548?style=flat-square)

### Datos y servicios

![MySQL](https://img.shields.io/badge/MySQL-4479A1?style=flat-square&logo=mysql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DC382D?style=flat-square&logo=redis&logoColor=white)
![Socket.IO](https://img.shields.io/badge/Socket.IO-010101?style=flat-square&logo=socketdotio&logoColor=white)
![Cloudinary](https://img.shields.io/badge/Cloudinary-3448C5?style=flat-square&logo=cloudinary&logoColor=white)
![Mercado Pago](https://img.shields.io/badge/Mercado_Pago-009EE3?style=flat-square)

### Calidad e infraestructura

![Jest](https://img.shields.io/badge/Jest-C21325?style=flat-square&logo=jest&logoColor=white)
![Pytest](https://img.shields.io/badge/Pytest-0A9EDC?style=flat-square&logo=pytest&logoColor=white)
![Playwright](https://img.shields.io/badge/Playwright-2EAD33?style=flat-square)
![Locust](https://img.shields.io/badge/Locust-43853D?style=flat-square)
![Swagger](https://img.shields.io/badge/Swagger-85EA2D?style=flat-square&logo=swagger&logoColor=black)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-2088FF?style=flat-square&logo=githubactions&logoColor=white)

---

## Funcionalidades

<table>
<tr>
<td width="50%" valign="top">

### Clientes

- Carta digital por sede.
- Carrito de compras.
- Pedidos para delivery y recojo.
- Pagos mediante Mercado Pago.
- Seguimiento en tiempo real.
- Reservas de mesas.
- Lista de espera.
- Perfil y fidelización.

</td>
<td width="50%" valign="top">

### Operaciones

- Tablero digital de cocina.
- Atención en mesa.
- Apertura y cierre de cuentas.
- Registro de pedidos.
- Control de estados.
- Gestión de inventario.
- Kardex de movimientos.
- Alertas operativas.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### Administración de sede

- Gestión de productos y categorías.
- Administración de mesas.
- Gestión de pedidos y reservas.
- Control de inventario.
- Configuración de portada.
- Reportes de ventas.

</td>
<td width="50%" valign="top">

### Administración global

- Gestión de múltiples sedes.
- Administración de usuarios.
- Configuración de parámetros.
- Programa de fidelización.
- Auditoría de operaciones.
- Reportes consolidados.

</td>
</tr>
</table>

---

## Estructura del repositorio

    raiz-andina/
    |
    |-- .github/
    |   +-- workflows/
    |
    |-- .kiro/
    |   +-- specs/
    |
    |-- backend/
    |   |-- app/
    |   |   |-- core/
    |   |   +-- modules/
    |   |       |-- domain/
    |   |       |-- application/
    |   |       |-- infrastructure/
    |   |       +-- presentation/
    |   |-- migrations/
    |   |-- scripts/
    |   +-- tests/
    |
    |-- frontend/
    |   |-- public/
    |   |-- src/
    |   |   |-- components/
    |   |   |-- hooks/
    |   |   |-- pages/
    |   |   |-- schemas/
    |   |   |-- services/
    |   |   |-- store/
    |   |   +-- utils/
    |   |-- tests/
    |   +-- e2e/
    |
    |-- docs/
    |   |-- arquitectura/
    |   |-- evidencias/
    |   +-- openapi/
    |
    |-- loadtests/
    +-- README.md

Las cuatro capas mostradas dentro de modules representan la organización interna de cada módulo.

## Metodología de desarrollo

El desarrollo combina **Scrum** y **Spec-Driven Development (SDD)** para mantener la trazabilidad entre los requisitos, las decisiones arquitectónicas, la implementación y las pruebas.

| Especificación | Documento |
|:---|:---|
| Requisitos funcionales y no funcionales | [requirements.md](.kiro/specs/requirements.md) |
| Arquitectura de software | [architecture.md](.kiro/specs/architecture.md) |
| Diseño de base de datos | [database.md](.kiro/specs/database.md) |
| Historias de usuario y aceptación | [user-stories.md](.kiro/specs/user-stories.md) |
| Tareas técnicas | [tareas-tecnicas.md](.kiro/specs/tareas-tecnicas.md) |
| Escenarios de calidad | [quality-scenarios.md](.kiro/specs/quality-scenarios.md) |
| Especificación general | [especificaciones-raiz-andina.md](.kiro/specs/especificaciones-raiz-andina.md) |

---

## Instalación y ejecución

### Requisitos previos

- Python 3.13.
- Node.js 24.11.1 y npm.
- MySQL 8.
- Redis.
- Git.
- Docker y Docker Compose, para la ejecución en contenedores.

Configurar las variables de entorno mediante las plantillas disponibles antes de iniciar el sistema.

### 1. Clonar el repositorio

    git clone https://github.com/Taquiri05/raiz-andina.git
    cd raiz-andina

### 2. Configurar el backend

    cd backend
    python -m venv venv
    .\venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    flask db upgrade
    python run.py

### 3. Configurar el frontend

Desde la raíz del proyecto, en otra terminal:

    cd frontend
    npm ci
    npm run dev

### 4. Acceder al sistema

| Servicio | Dirección |
|:---|:---|
| Frontend | http://localhost:5173 |
| Backend REST | http://localhost:5000 |
| Swagger UI | http://localhost:5000/apidocs/ |

Swagger UI debe estar habilitado en la configuración correspondiente.

### Ejecución con Docker Compose

Desde la raíz del repositorio, con las variables de entorno configuradas:

    docker compose up --build

Docker Compose inicia MySQL, Redis, migraciones, backend, worker, scheduler y frontend. El worker y el scheduler son procesos independientes y esperan a que termine la migración.

## Sistema desplegado · Entrega del Sprint 3

La [aplicación web](https://raiz-andina.com) se sirve desde Cloudflare Pages. [La API](https://api.raiz-andina.com/api/health/ready) entra por Amazon CloudFront y un ALB interno. En AWS Ohio (`us-east-2`), ECS Fargate ARM64 ejecuta la API Flask/Socket.IO, el worker RQ y el scheduler en servicios independientes. Amazon RDS MySQL 8.4 LTS almacena los datos y Amazon ElastiCache Valkey gestiona caché, colas y eventos.

- [Evidencias de la entrega y recorrido de cinco minutos](docs/evidencias/sprint3/actividad-3/RESUMEN.md)
- [Diagramas C4 editables y láminas para exponer](docs/arquitectura/c4-despliegue.md)
- [Procedimiento de integración, despliegue manual y reversión](docs/despliegue.md)

GitHub mantiene el código. La publicación del backend usa Docker Buildx, Amazon ECR y revisiones ECS por digest. El CI/CD automático queda fuera de esta entrega.

Consultar la [guía de Docker e integración continua](docs/ci-docker.md) para la configuración detallada.

---

## Documentación de la API

<div align="center">

![OpenAPI](https://img.shields.io/badge/OpenAPI-6BA539?style=for-the-badge&logo=openapiinitiative&logoColor=white)
![Swagger](https://img.shields.io/badge/Swagger-85EA2D?style=for-the-badge&logo=swagger&logoColor=black)

### 146 operaciones REST documentadas

</div>

La documentación de la API permite consultar los endpoints, parámetros, esquemas, mecanismos de autenticación y respuestas del sistema.

| Recurso | Acceso |
|:---|:---|
| Especificación OpenAPI | [openapi.json](docs/openapi/openapi.json) |
| Progreso de documentación | [PROGRESO.md](docs/openapi/PROGRESO.md) |
| Documentación interactiva | Swagger UI |

---

## Pruebas automatizadas

<div align="center">

![Jest](https://img.shields.io/badge/Jest-190%2F190_aprobadas-2E7D32?style=for-the-badge)
![Suites](https://img.shields.io/badge/Suites-20%2F20-2E7D32?style=for-the-badge)
![Build](https://img.shields.io/badge/Build-Exitoso-2E7D32?style=for-the-badge)

</div>

### Backend - Pytest

Se dispone de pruebas unitarias, de integración y de arquitectura.

| Indicador histórico | Resultado |
|:---|---:|
| Cobertura de líneas acreditada | 94.96 % |
| Fecha de medición | 24/11/2026 |

La cobertura del backend corresponde a una ejecución histórica exitosa y no a una nueva medición posterior al rediseño.

**Ejecución desde backend:**

    pip install -r requirements-dev.txt
    python -m pytest

### Frontend - Jest

Resultados de la Actividad 2 con el entorno instalado, el 29/11/2026:

| Indicador | Resultado |
|:---|---:|
| Pruebas aprobadas | 190/190 |
| Suites aprobadas | 20/20 |
| Pruebas fallidas | 0 |
| Cobertura de líneas | 24,00 % |
| Cobertura de sentencias | 23,49 % |
| Cobertura de ramas | 23,11 % |
| Cobertura de funciones | 20,49 % |
| Compilación de producción | Exitosa |

![Cobertura Jest](https://img.shields.io/badge/Cobertura_Jest-24%25-E6A23C?style=flat-square)
![Contraste](https://img.shields.io/badge/Contraste-25%2F25-2E7D32?style=flat-square)

**Ejecución desde frontend:**

    npm test
    npm test -- --coverage
    npm run build
    npm run contraste

### Pruebas E2E - Playwright

El sistema dispone adicionalmente de pruebas de extremo a extremo.

La [Actividad 1](docs/evidencias/sprint3/actividad-1-validacion-e2e.md) registra 171 casos aprobados y uno omitido de Cloudinary entre los 172 seleccionados sin `@mp`.

Playwright exige `raiz_andina_e2e` y una cuenta con privilegios limitados a ese esquema. Comprueba `/api/health` y MySQL antes del reinicio. Con `PW_E2E_DB=0` conserva las tablas y aplica la misma verificación de aislamiento.

### Integración continua

GitHub Actions ejecuta pytest, Jest, Playwright y auditorías de dependencias. Las auditorías productivas son obligatorias para el control final de CI.

[Consultar configuración de CI](.github/workflows/ci.yml)

---

## Atributos de calidad

<div align="center">

### 25 escenarios de calidad · 9 atributos

![Performance](https://img.shields.io/badge/Rendimiento-Evaluado-795548?style=flat-square)
![Security](https://img.shields.io/badge/Seguridad-Evaluada-795548?style=flat-square)
![Integrity](https://img.shields.io/badge/Integridad-Evaluada-795548?style=flat-square)

</div>

| Atributo | Escenarios definidos |
|:---|---:|
| Rendimiento | 3 |
| Escalabilidad | 2 |
| Disponibilidad | 3 |
| Seguridad | 4 |
| Integridad | 7 |
| Modificabilidad | 2 |
| Usabilidad | 2 |
| Observabilidad | 1 |
| Portabilidad | 1 |
| **Total** | **25** |

### Pruebas de carga - Locust

<div align="center">

![Usuarios](https://img.shields.io/badge/Usuarios_virtuales-2000-C76B42?style=for-the-badge)
![Peticiones](https://img.shields.io/badge/Peticiones_E4-568339-795548?style=for-the-badge)

</div>

| Usuarios virtuales | Configuración | Peticiones | Errores | p95 agregado |
|---:|:---:|---:|---:|---:|
| 100 | A | 27 206 | 0 | 16 ms |
| 500 | A | 154 415 | 0 | 44 ms |
| 1000 | A | 394 075 | 0 | 1700 ms |
| 1000 | B | 489 108 | 0 | 27 ms |
| 2000 | A | 568 339 | 0 | 7400 ms |

**Configuración A:** un worker con ocho hilos.

**Configuración B:** cuatro workers con ocho hilos, evaluada experimentalmente.

La configuración B presentó mejores resultados con 1000 usuarios, aunque la comparación no fue completamente controlada.

La prueba de 2000 usuarios no presentó errores registrados, pero mostró una degradación significativa de la latencia.

### Disponibilidad ante la caída de Redis

La implementación del patrón Circuit Breaker mejoró el comportamiento observado durante las pruebas locales.

| Indicador | Antes | Después |
|:---|---:|---:|
| Errores registrados | 883 | 0 |
| Latencia p95 agregada | 30 000 ms | 240 ms |

### Validaciones adicionales

| Escenario | Resultado | Veredicto |
|:---|:---|:---|
| ESC-03 | 1000 eventos entregados y p95 de 73.27 ms | Cumple la latencia medida |
| ESC-05 | Comunicación entre dos réplicas mediante Redis | Parcial |
| ESC-14 | Una reserva y nueve conflictos controlados | Cumple |
| ESC-15 | 20 pagos y consistencia entre stock y kardex | Cumple la medida evaluada |

> Las mediciones corresponden a entornos locales. No constituyen una certificación del rendimiento o disponibilidad en producción.

---

## Entregables del Sprint 2

| N.º | Entregable | Estado |
|:---:|:---|:---|
| 01 | Código fuente organizado según la arquitectura | ![Cumplido](https://img.shields.io/badge/Cumplido-2E7D32?style=flat-square) |
| 02 | Primera versión funcional | ![Cumplido](https://img.shields.io/badge/Cumplido-2E7D32?style=flat-square) |
| 03 | Documentación OpenAPI y Swagger | ![Cumplido](https://img.shields.io/badge/Cumplido-2E7D32?style=flat-square) |
| 04 | Pruebas Jest y reporte de cobertura | ![Cumplido](https://img.shields.io/badge/Cumplido-2E7D32?style=flat-square) |
| 05 | Evidencias de validación de atributos de calidad | ![Cumplido](https://img.shields.io/badge/Cumplido-2E7D32?style=flat-square) |

> **Nota:** Los cinco entregables cuentan con documentación y evidencias. Algunos escenarios de calidad mantienen resultados parciales o pendientes de validación completa.

## Documentación y evidencias

| Documento | Descripción |
|:---|:---|
| [Evidencias Sprint 2](docs/evidencias-sprint2.md) | Actividades, entregables y resultados. |
| [Arquitectura](.kiro/specs/architecture.md) | Diseño y decisiones arquitectónicas. |
| [Base de datos y caché](docs/arquitectura/base-de-datos-y-cache.md) | Persistencia, índices y estrategia de caché. |
| [SOLID y patrones](docs/arquitectura/solid-y-patrones.md) | Aplicación de principios y patrones. |
| [OpenAPI](docs/openapi/openapi.json) | Especificación de la API REST. |
| [Cobertura backend](docs/evidencias/cobertura-backend/RESUMEN.md) | Evidencia histórica de Pytest. |
| [Cobertura frontend](docs/evidencias/cobertura-frontend/RESUMEN.md) | Evidencia histórica de Jest. |
| [Pruebas de carga](docs/evidencias/carga/RESUMEN.md) | Resultados de Locust. |
| [Escenarios evaluados](docs/evidencias/escenarios/RESUMEN.md) | Evidencias individuales de calidad. |
| [Docker y CI](docs/ci-docker.md) | Guía de infraestructura y automatización. |

Los archivos históricos conservan los resultados de sus respectivas ejecuciones.

---

## Limitaciones y trabajo futuro

- [ ] Incrementar la cobertura de pruebas Jest.
- [ ] Completar la validación entre réplicas bajo carga.
- [ ] Evaluar la recuperación ante la caída de una réplica.
- [ ] Repetir las pruebas de carga en condiciones controladas.
- [ ] Completar las pruebas de usabilidad con usuarios reales.
- [ ] Optimizar el tamaño de los archivos JavaScript.
- [ ] Validar los atributos de calidad en producción.

## Seguridad de la configuración

Las credenciales de MySQL, JWT, Mercado Pago, Cloudinary y demás servicios externos deben administrarse mediante variables de entorno.

Los archivos .env que contienen credenciales reales no deben publicarse en el repositorio.

---

<div align="center">

## Raíz Andina

**Sistema Integral de Pedidos y Gestión**

Desarrollado por **Jhonatan Conde Taquiri**

Ingeniería de Sistemas

Universidad Nacional de San Cristóbal de Huamanga

Ayacucho, Perú · 2026

---

![UNSCH](https://img.shields.io/badge/UNSCH-Ingeniería_de_Sistemas-795548?style=for-the-badge)
![Academic](https://img.shields.io/badge/Proyecto-Académico_2026-C76B42?style=for-the-badge)

</div>
