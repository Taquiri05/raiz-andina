# Acta del Sprint 4 — KDS, notificaciones y paneles de administración (cierre del MVP)

| Dato | Valor |
|------|-------|
| **Fase** | 2 — Construcción del MVP |
| **Fechas** | Registradas: Paso 12 el 25/09/2026 y Paso 13 el 27/09/2026 (el Paso 14 se registra en el Sprint 1). El Paso 7 no tiene fecha registrada. |
| **Tag de Git** | `v0.4-mvp` |

## 1. Planning
- **Objetivo:** cocina y administración de sede operando en tiempo real; cierre del MVP.
- **HU comprometidas:** HU-31, 32, 33 y 34.
- **Pasos:** 7 (backend del KDS), 12 (tablero de cocina) y 13 (panel del Administrador de Sede).

## 2. Avance
- **Terminado:** tablero KDS por sede con tiempo real, COCINA avanza hasta LISTO, el Admin de Sede registra la entrega (ENTREGADO), avisos por sala solo para quien corresponde, y panel del Admin de Sede (productos y pedidos).
- **Bugs corregidos:**
  - Cuatro `<header>` por columna rompían un test del Paso 8; se cambiaron a `<div>`.
  - Procesos zombie del reloader de Werkzeug servían configuración vieja entre corridas.
- **Cambios justificados:** endpoint dev-only para forzar el pago confirmado (solo existe fuera de producción, con test que lo verifica); `sede_id` opcional en `GET /api/admin/pedidos` para SUPER_ADMIN; datos del cliente en el detalle del pedido.
- **Impedimentos:** sin cuenta de pago disponible, el KDS se probó con ese endpoint dev-only.
- **Pruebas:** pytest 389/389 (Paso 7), 393/393 (Paso 12) y 399/399 (Paso 13); Playwright 20/20 (Paso 12) y 29/29 (Paso 13).

## 3. Review
- **Incremento:** MVP completo con el ciclo de un pedido de punta a punta: el cliente pide y paga, cocina prepara y el Admin de Sede entrega.
- **Observaciones del docente:** sin registro.

## 4. Retrospectiva
- **Qué funcionó:** un prompt por paso con pruebas incluidas y revisión de cada paso antes de avanzar.
- **Qué mejorar:** el git local se inicializó recién el 29/09; todo el MVP se construyó sin control de versiones.
- **Acción:** reconstruir el historial en commits por fase y sprint (commits 1 a 11) y usar un commit por paso desde el 13.
