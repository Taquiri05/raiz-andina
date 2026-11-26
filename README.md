# Raíz Andina

Sistema web de gestión para el restaurante Raíz Andina, desarrollado con
metodología SDD (Spec-Driven Development) y Scrum para el curso IS-488
Pruebas y Aseguramiento de Calidad — UNSCH 2026.

## Tecnología

- **Backend:** Python, Flask, SQLAlchemy y JWT.
- **Frontend:** React, Vite y Tailwind CSS.
- **Datos y tiempo real:** MySQL 8, Redis y Socket.IO.
- **Pruebas:** pytest y Playwright.

## Módulos

1. Carta digital por sede y pedidos para clientes e invitados (delivery, recojo y en mesa).
2. Pagos con Mercado Pago y seguimiento de pedidos en tiempo real.
3. Reservas con asignación de mesas, llegada y No-show.
4. Tablero de cocina (KDS).
5. Atención en mesa para el Mozo: cuentas, pedidos en mesa y cobro presencial.
6. Fidelización: puntos, niveles y cupones.
7. Inventario con descuento automático por venta.
8. Administración de sede y administración global: sedes, parámetros, auditoría y métricas del día.

## Ejecución y pruebas

Consulta las especificaciones en [`.kiro/specs`](.kiro/specs) y la guía del
prototipo en [`docs/prototipo`](docs/prototipo). Los comandos de cada
aplicación están en `backend/` y `frontend/`; el frontend se compila con
`npm run build` y sus recorridos E2E se ejecutan con `npm run test:e2e`.

El [resumen de evidencias del Sprint 2](docs/evidencias-sprint2.md) reúne las actividades, los entregables y sus resultados.
