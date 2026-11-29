# Avance de la documentación OpenAPI (etapa 2)

Generadores en el directorio temporal de la sesión; la fuente definitiva son los YAML de `backend/docs/openapi/`.

| Bloque | Módulo | Operaciones | Estado | Fecha |
|---|---|---|---|---|
| 1 | Autenticación y usuarios | 12 | Documentado y probado | 2026-11-26 |
| 2 | Carta: categorías, platillos y métricas | 15 | Documentado y probado (113 passed) | 2026-11-26 |
| 3 | Carta: recomendado, favoritos y calificaciones | 8 | Documentado y probado (137 passed) | 2026-11-26 |
| 4 | Inventario | 15 | Documentado y probado (182 passed) | 2026-11-26 |
| 5 | Reservas | 12 | Documentado y probado (218 passed) | 2026-11-26 |
| 6 | Administración, cocina y alertas de demora | 13 | Documentado y probado (257 passed) | 2026-11-26 |
| 7 | Sedes, configuración y parámetros | 13 | Documentado y probado (296 passed) | 2026-11-26 |
| 8 | Atención en mesa y mesas | 13 | Documentado y probado (335 passed) | 2026-11-26 |
| 9 | Fidelización y comprobantes | 14 | Documentado y probado (377 passed) | 2026-11-26 |
| 10 | Para llevar, pedidos, reembolsos y lista de espera | 13 | Documentado y probado (416 passed) | 2026-11-26 |
| 11 | Desarrollo (`/api/dev`) y salud (`/api/health`) | 5 | Documentado y probado (432 passed) | 2026-11-26 |
| Sprint 3 · 2.7 | Liveness y readiness | 2 | Documentado y exportado | 2026-11-29 |

**Línea base histórica:** 11 operaciones de la etapa 1, 12 del bloque 1 y 121 de los bloques 2 a 11 = 144 de 144 operaciones `/api/`.
Cierre (2026-11-26): suite completa de pytest, 2289 pruebas correctas (una corrida). Después se ajustaron solo YAML a
partir de las respuestas reales grabadas en esa corrida, y se volvieron a ejecutar `test_swagger.py` y las 13 de
arquitectura.

La Actividad 2 deja 146 operaciones en 126 rutas según la exportación local. Salud mantiene el contrato anterior y agrega los contratos de proceso y disponibilidad.

