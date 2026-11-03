# Acta del Sprint 2 — Menú Digital

| Dato | Valor |
|------|-------|
| **Fase** | 2 — Construcción del MVP |
| **Fechas** | Registrada: Paso 9 el 25/09/2026. El Paso 4 no tiene fecha registrada. |
| **Tag de Git** | `v0.2-sprint2` |

## 1. Planning
- **Objetivo:** carta digital por sede, con gestión de productos y fotos.
- **HU comprometidas:** HU-07, 08, 09, 10 y 11.
- **Pasos:** 4 (backend del Menú Digital) y 9 (frontend: carta con parallax GSAP).

## 2. Avance
- **Terminado:** selección de sede, carta por categorías con disponibilidad real (RN-07), CRUD de productos con RBAC por sede, fotos en Cloudinary (JPG/PNG/WebP, máx. 5 MB) y producto agotado manual.
- **Bugs corregidos:**
  - Nombre de producto duplicado en una sede daba 500; ahora 409 claro.
  - Dos tests del Paso 8 asumían que `/` era el destino final; se actualizaron al nuevo flujo de elección de sede.
- **Cambio no pedido:** `seed_productos()` (18 productos, 6 por sede), porque la base no tenía ninguno.
- **Impedimentos:** ninguno registrado.
- **Pruebas:** pytest 245/245 (Paso 4); Playwright 11/11 (Pasos 8 y 9).

## 3. Review
- **Incremento:** carta pública por sede con parallax y productos agotados visibles.
- **Observaciones del docente:** sin registro. Las skills de diseño (Impeccable y Emil Design Eng) se instalaron por su recomendación (25/09).

## 4. Retrospectiva
- **Qué funcionó:** adaptar el código heredado en vez de duplicarlo y usar datos sembrados para las pruebas.
- **Qué mejorar:** los prompts de frontend deben correrse desde la terminal real; el panel embebido no carga Impeccable.
- **Acción:** correr siempre los prompts de frontend desde la terminal.
