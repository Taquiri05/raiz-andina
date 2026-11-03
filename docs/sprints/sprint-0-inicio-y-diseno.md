# Acta del Sprint 0 — Inicio y diseño

| Dato | Valor |
|------|-------|
| **Fase** | 1 — Inicio y diseño |
| **Fechas** | Estructura en 4 fases adaptada el 04/10/2026; decisiones de arquitectura ADR-11 y ADR-12 y C4 nivel 1 aprobado el 31/10/2026. Sin fecha exacta de inicio ni de cierre. |
| **Tag de Git** | `v0.0-sprint0` (pendiente, se crea con el commit de CI) |
| **Estado** | En cierre: falta CI y primer push |

## 1. Planning
- **Objetivo:** dejar listas las bases del proyecto: metodología, requisitos, arquitectura, prototipo y entorno.
- **HU comprometidas:** ninguna (sprint de diseño).

## 2. Avance
- **Terminado:**
  - Especificaciones SDD: `requirements.md` (52 HU en `user-stories.md`), `architecture.md` (11 ADR), `database.md` (24 tablas), `quality-scenarios.md` (21 escenarios) y resumen del proyecto.
  - ADR-10: integración de IA fuera de alcance (04/10).
  - ADR-11: Cloudflare como capa de borde (31/10).
  - ADR-12: CI/CD con GitHub Actions (31/10).
  - C4 nivel 1 aprobado (31/10); nivel 2 como borrador (31/10).
  - Prototipo interactivo de alta fidelidad, con enlace en `docs/prototipo/README.md`.
- **Movido a la Fase 4:** ajustes del C4 nivel 2, C4 nivel 3, wireframes e identidad visual.
- **Pendiente:** validación del prototipo con el docente, CI (GitHub Actions) con Docker Compose y repositorio remoto en GitHub.
- **Impedimentos:** ninguno registrado.
- **Pruebas:** no aplica (sin código en este sprint).

## 3. Review
- **Incremento:** documentación de diseño en `.kiro/specs/` y `docs/`.
- **Observaciones del docente:** recomendó Cloudflare, pidió despliegue automático y el orden Scrum + SDD en 4 fases (indicaciones recogidas en ADR-11, ADR-12 y la estructura del 04/10).

## 4. Retrospectiva
- **Qué funcionó:** el plan es corregible: cada indicación del docente se llevó a las especificaciones en el mismo momento.
- **Qué mejorar:** el repositorio no tuvo git hasta el 29/09; el historial se reconstruye a partir de los commits 1 a 11.
- **Acción:** cerrar el sprint con CI y tag `v0.0-sprint0`.
