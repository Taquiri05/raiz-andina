# Pruebas E2E vigiladas

Pruebas que han fallado alguna vez sin causa conocida. No se ocultan ni se descartan: se vigilan.

| Prueba | Qué falló | Ocurrencias |
|---|---|---|
| `paso21-fidelizacion` — «edita los niveles… valores de fábrica» | Falló una vez el 07/11/2026; las capturas se sobrescribieron | 1 |
| Escenario 3 de `verificar_lista_espera_concurrente.py` | Falló una vez en la primera ejecución («1 creada y 0 con límite»), mientras el aviso en vivo reintentaba publicar a un Redis inexistente | 1 |
| `accesibilidad` — «el tablero de cocina no tiene violaciones serias o críticas» | Tiempo de espera de 30 s agotado el 09/11/2026 (V18c, corrida 2 de Playwright, 09:48); el tablero tenía ~393 pedidos en «Recibido» acumulados en la base de desarrollo. Repetida sola: pasó (7 de 7 del archivo, 48 s). Solo se conservó el resumen del error; la captura y la traza se sobrescribieron al repetir | 1 |

## Diagnosticadas (ya no se vigilan)

* **`paso19-alertas-demora`** — causa: redondeo de `DATETIME(0)` frente a un límite `ahora` con microsegundos en el listado de alertas (ver `docs/notas-divergencias-specs.md` §17.1). Corregido en el listado del día. Tras la corrección: 50 de 50 (`--repeat-each=10 --workers=1`, 5 casos).

## Escenario 3 del script de concurrencia

Sondeo con `--diagnostico`: 5 corridas × 100 iteraciones, 0 fallos en 500 (cota superior ~0,6 % al 95 %), sin violaciones de regla. Causa sin comprobar; la hipótesis de la lentitud por Redis inexistente no se pudo medir a escala. Sigue vigilado con 1 ocurrencia.

## Regla cuando una de ellas falla

1. **Copiar la evidencia antes de repetir.** Playwright borra `frontend/test-results/` al empezar la corrida siguiente. Antes de volver a correr:
   `cp -r frontend/test-results frontend/sondeo-AAAA-MM-DD-hhmm` (las carpetas `frontend/sondeo*/` están ignoradas por git).
   Cada falla ya deja traza y captura (`trace: retain-on-failure`, `screenshot: only-on-failure` en `playwright.config.js`).
2. **Repetirla sola** (`npx playwright test e2e/<spec> -g "<título>"`).
3. **Reportarla como «fallo vigilado»**, separada de los fallos del paso en curso, y no atribuirla al paso ni ocultarla.
4. **Contar la ocurrencia** sumándola a la tabla de arriba.

## Segunda ocurrencia

Si la misma prueba falla una segunda vez, deja de ser una intermitencia aceptada: se abre un mini paso de diagnóstico (sondeo con `--repeat-each`, lectura de trazas, hipótesis y corrección) antes de seguir con funcionalidad nueva.


## Base de los E2E y evidencia por corrida (09/11/2026)

* Playwright usa por defecto la base `raiz_andina_e2e`, que se reinicia antes de arrancar el backend (esquema por migraciones + seed). `PW_E2E_DB=0` usa la base de desarrollo, sin reinicio. Con la base E2E nunca se reutiliza un backend ya abierto, y el `globalSetup` aborta si `/api/health` no informa `database = raiz_andina_e2e`.
* La evidencia ya **no se sobrescribe**: cada corrida escribe en `frontend/test-results/<PW_RUN_ID>/` y `frontend/playwright-report/<PW_RUN_ID>/` (`PW_RUN_ID` es una marca de tiempo UTC `aaaammddhhmmss`, o el valor que se defina). La regla de «copiar la evidencia antes de repetir» sigue valiendo para copias fuera del repositorio.
* Cambio de datos: con la base limpia el tablero de cocina arranca con columnas vacías. Eso destapó que el texto vacío («Sin pedidos en …») usaba `text-slate-500` sobre fondo oscuro (contraste insuficiente); la prueba de accesibilidad del tablero fallaba con la regla `color-contrast` (2 corridas, determinista). Corregido con `text-slate-400` (ver `docs/notas-divergencias-specs.md` §24.3). No es la intermitencia por tiempo de espera de la tabla de arriba, que sigue vigilada con 1 ocurrencia.


## Clave pública de prueba de Mercado Pago (`MP_PUBLIC_KEY_TEST`)

* La clave ya no está en el repositorio. Se define en `frontend/.env.local` (ignorado por git; plantilla `frontend/.env.example`) o en el entorno del proceso; `playwright.config.js` carga ese archivo solo si existe y sin pisar variables ya definidas.
* Los 3 specs `@mp` (`paso11-pago-mercadopago`) se **omiten con el aviso** «falta MP_PUBLIC_KEY_TEST; defínela en frontend/.env.local» únicamente cuando la variable falta; si está definida, corren como siempre. El conteo de la puerta sin `@mp` no cambia.
* En CI el trabajo `@mp` toma el valor del secreto `MP_PUBLIC_KEY`; los dos trabajos de E2E fijan `PW_E2E_DB=0` porque usan su propia base (`raiz_andina_ci`).
