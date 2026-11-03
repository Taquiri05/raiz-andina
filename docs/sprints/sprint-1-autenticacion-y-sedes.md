# Acta del Sprint 1 — Autenticación y gestión de sedes

| Dato | Valor |
|------|-------|
| **Fase** | 2 — Construcción del MVP |
| **Fechas** | Registradas: Paso 8 el 25/09/2026 y Paso 14 el 27/09/2026. Los Pasos 2 y 3 no tienen fecha registrada. |
| **Tag de Git** | `v0.1-sprint1` |

## 1. Planning
- **Objetivo:** acceso seguro por rol y sede, y administración de sedes y cuentas.
- **HU comprometidas:** HU-01, 02, 03, 04, 05 y 48.
- **Pasos:** 2 (Autenticación y Seguridad), 3 (completar Auth), 8 (frontend: cimientos) y 14 (panel del Súper Administrador).

## 2. Avance
- **Terminado:** registro, login JWT con rol y sede, refresh, logout con revocación, compra como invitado, RBAC por sede, límite de intentos de login (ESC-10), CRUD de sedes y cuentas (solo SUPER_ADMIN) y rutas protegidas para las 3 experiencias.
- **Bugs corregidos:**
  - `/api/usuarios` permitía a ADMIN_SEDE gestionar cuentas; ahora solo SUPER_ADMIN (RF-AUT-08).
  - `JWT_ACCESS_TOKEN_EXPIRES` estaba en 8 h (herencia del proyecto anterior); ahora 15 min.
- **Impedimentos:** ninguno grave. El límite de 5 logins/min dio 429 en una corrida repetida de Playwright (comportamiento correcto de ESC-10); en desarrollo se subió a 100/min.
- **Pruebas:** pytest 181/181 (Paso 2) y 209/209 (Paso 3); Playwright 7/7 (Paso 8) y 36/36 al cerrar el Paso 14.

## 3. Review
- **Incremento:** login y registro funcionales con los 4 roles, selección de sede y panel de Súper Administrador con sedes y cuentas.
- **Observaciones del docente:** sin registro.

## 4. Retrospectiva
- **Qué funcionó:** probar el contrato de auth con `curl` real y blindar el Paso 8 con Playwright.
- **Qué mejorar:** el frontend heredado se auditó tarde (24/09) y obligó a rehacer los cimientos.
- **Acción:** auditar el estado real antes de dar una fase por cerrada.
