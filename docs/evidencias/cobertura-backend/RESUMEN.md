# Cobertura del backend (Sprint 2, IS-488)

- **Fecha de ejecución:** 2026-11-24, de 23:24 a 23:33 (hora del equipo).
- **Código medido:** `main` en `0b6d8d9` más los cambios locales sin commit (Swagger/OpenAPI).
- **Entorno:** `backend/venv`, pytest 8.3.4, pytest-cov 6.0.0, coverage.py 7.16.1; pruebas sobre SQLite.
- **Comando** (desde `backend/`):

```powershell
.\venv\Scripts\python.exe -m pytest -q --cov=app --cov-config=.coveragerc --cov-report=term --cov-report=xml:coverage.xml --cov-report=html:htmlcov
```

## Resultado

- **Pruebas:** 1857 pasaron, 0 fallaron (112 advertencias), en 562,83 s.
- **Cobertura de líneas:** 94,96 % (11674/12293).
- **Cobertura de ramas:** 87,81 % (2197/2502).
- **Cobertura combinada** (la que muestra `TOTAL` en consola): 93,75 %.
- No hay porcentaje mínimo obligatorio (`fail_under`).

Se excluyen pruebas, migraciones, scripts y `dev_routes.py`.

## Cobertura por módulo

Las marcas 🔻 señalan los 5 grupos con menor cobertura combinada (1 = el menor).

| Módulo | Líneas | % líneas | Ramas | % ramas | % combinado | Menor |
|---|---:|---:|---:|---:|---:|---|
| `modules/atencion_mesa` | 683/709 | 96,33 % | 124/148 | 83,78 % | 94,17 % |  |
| `modules/autenticacion` | 617/655 | 94,20 % | 103/122 | 84,43 % | 92,66 % | 🔻 4 |
| `modules/cocina` | 57/61 | 93,44 % | 5/6 | 83,33 % | 92,54 % | 🔻 3 |
| `modules/fidelizacion` | 729/752 | 96,94 % | 139/156 | 89,10 % | 95,59 % |  |
| `modules/inventario` | 1037/1119 | 92,67 % | 260/312 | 83,33 % | 90,64 % | 🔻 1 |
| `modules/lista_espera` | 471/490 | 96,12 % | 81/86 | 94,19 % | 95,83 % |  |
| `modules/menu` | 925/974 | 94,97 % | 149/170 | 87,65 % | 93,88 % |  |
| `modules/notificaciones` | 406/424 | 95,75 % | 76/92 | 82,61 % | 93,41 % |  |
| `modules/pagos` | 1616/1717 | 94,12 % | 269/316 | 85,13 % | 92,72 % | 🔻 5 |
| `modules/pedidos` | 1005/1051 | 95,62 % | 219/238 | 92,02 % | 94,96 % |  |
| `modules/reportes` | 944/990 | 95,35 % | 159/170 | 93,53 % | 95,09 % |  |
| `modules/reservas` | 823/862 | 95,48 % | 225/252 | 89,29 % | 94,08 % |  |
| `modules/sedes` | 492/529 | 93,01 % | 113/132 | 85,61 % | 91,53 % | 🔻 2 |
| `core` | 714/721 | 99,03 % | 183/194 | 94,33 % | 98,03 % |  |
| Resto de `app/` (fuera de `modules` y `core`) | 1155/1239 | 93,22 % | 92/108 | 85,19 % | 92,58 % | |
| **Total** | 11674/12293 | 94,96 % | 2197/2502 | 87,81 % | 93,75 % | |

La fila «Resto de `app/`» no entra en la clasificación; se incluye para que la tabla cuadre con el total.

## Archivos con menor cobertura

Hay **12 archivos empatados en 0 %**, así que no existe un único grupo de 5. Se marcan con 🔻 los 5 primeros según un criterio de desempate: más líneas sin cubrir y, a igualdad, orden alfabético. Ninguno tiene ramas.

| # | Archivo (en `app/`) | Líneas cubiertas | % |
|---:|---|---:|---:|
| 🔻 1 | `modules/pagos/presentation/jobs.py` | 0/25 | 0,00 % |
| 🔻 2 | `modules/lista_espera/presentation/jobs.py` | 0/9 | 0,00 % |
| 🔻 3 | `integrations/mailer.py` | 0/5 | 0,00 % |
| 🔻 4 | `jobs/pago_jobs.py` | 0/2 | 0,00 % |
| 🔻 5 | `routes/auth_routes.py` | 0/2 | 0,00 % |
| 6 | `routes/cocina_routes.py` | 0/2 | 0,00 % |
| 7 | `routes/mesas_routes.py` | 0/2 | 0,00 % |
| 8 | `routes/reservas_routes.py` | 0/2 | 0,00 % |
| 9 | `routes/sede_routes.py` | 0/2 | 0,00 % |
| 10 | `routes/usuarios_routes.py` | 0/2 | 0,00 % |
| 11 | `schemas/pago_schema.py` | 0/2 | 0,00 % |
| 12 | `schemas/sede_schema.py` | 0/2 | 0,00 % |

En conjunto suman 57 líneas sin cubrir.

## Archivos de esta evidencia

- `coverage.xml`: informe completo en formato Cobertura.
- El informe HTML (`htmlcov`) no se guarda aquí porque supera 5 MB (12,7 MB). El comando anterior lo regenera en `backend/htmlcov/`, y CI lo publica como artefacto `backend-coverage`.
