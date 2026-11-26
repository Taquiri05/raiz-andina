# Cobertura del frontend con Jest

Actividad 7 del Sprint 2. Se conservaron los 156 casos de las pruebas de Node y se agregaron 28 casos de reglas de negocio, servicios y componentes. Jest ejecutó **184 pruebas en 19 archivos**, todas exitosas.

## Reproducción

Desde la raíz del repositorio, con Node.js 24 y la instalación fijada en el lockfile.

```powershell
Set-Location -LiteralPath frontend
npm ci
npm test
npm run test:coverage
```

Jest publica el resumen de texto en la terminal y genera LCOV y JSON en frontend/coverage/. CI sube esa carpeta como el artefacto frontend-coverage.

## Cobertura por carpeta

Cada celda indica el porcentaje y la cantidad cubierta sobre el total. El total de Jest incluye todos los archivos JS y JSX de frontend/src/.

| Carpeta | Líneas | Ramas | Funciones | Sentencias |
| --- | ---: | ---: | ---: | ---: |
| Raíz de src/ | 0.00 % (0/4) | 0.00 % (0/4) | 0.00 % (0/3) | 0.00 % (0/5) |
| src/components/ | 29.80 % (543/1822) | 25.29 % (528/2088) | 22.52 % (179/795) | 26.55 % (578/2177) |
| src/hooks/ | 5.62 % (19/338) | 1.73 % (3/173) | 3.54 % (4/113) | 4.90 % (20/408) |
| src/lib/ | 100.00 % (1/1) | — | 100.00 % (1/1) | 100.00 % (1/1) |
| src/pages/ | 0.00 % (0/1971) | 0.00 % (0/1654) | 0.00 % (0/682) | 0.00 % (0/2273) |
| src/schemas/ | 62.50 % (25/40) | 80.00 % (16/20) | 53.33 % (8/15) | 61.70 % (29/47) |
| src/services/ | 15.70 % (38/242) | 23.97 % (29/121) | 4.92 % (15/305) | 11.17 % (43/385) |
| src/store/ | 66.22 % (49/74) | 78.79 % (26/33) | 67.24 % (39/58) | 68.18 % (60/88) |
| src/utils/ | 80.79 % (677/838) | 65.69 % (720/1096) | 82.26 % (255/310) | 78.61 % (893/1136) |
| **Total** | 25.36 % (1352/5330) | 25.47 % (1322/5189) | 21.95 % (501/2282) | 24.90 % (1624/6520) |

## Limitaciones

- Los casos cubren sobre todo utilidades, esquemas, carritos y componentes seleccionados. Las páginas completas y muchos hooks y servicios quedan pendientes.
- Las pruebas de interacción usan jsdom y el transporte HTTP está simulado. El informe mide código JavaScript y JSX. El flujo completo en navegador, la integración con el backend y pagos quedan fuera de esta medición.
- El informe se genera sin umbral mínimo. El archivo coverage-summary.json de esta carpeta conserva las métricas del reporte generado y usa rutas relativas al repositorio.
