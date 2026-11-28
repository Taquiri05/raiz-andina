# Cobertura del frontend con Jest

## Actualización del 27/11/2026

IS-488 Arquitectura de Software — UNSCH.

Validación de las pruebas automatizadas del frontend después del rediseño de las interfaces de Raíz Andina.

## Resultados de ejecución

| Indicador | Resultado |
|:---|---:|
| Suites aprobadas | 20/20 |
| Pruebas aprobadas | 188/188 |
| Pruebas fallidas | 0 |
| Tiempo de ejecución con cobertura | 14.621 s |

## Reporte de cobertura

| Métrica | Cubiertos | Total | Cobertura |
|:---|---:|---:|---:|
| Líneas | 1400 | 5862 | 23.88 % |
| Sentencias | 1684 | 7193 | 23.41 % |
| Funciones | 515 | 2520 | 20.43 % |
| Ramas | 1385 | 5980 | 23.16 % |

## Comparación con la medición anterior

| Indicador | Anterior | Actual |
|:---|---:|---:|
| Pruebas | 184 | 188 |
| Suites | 19 | 20 |
| Líneas | 25.36 % | 23.88 % |
| Sentencias | 24.90 % | 23.41 % |
| Funciones | 21.95 % | 20.43 % |
| Ramas | 25.47 % | 23.16 % |

Se incorporaron cuatro pruebas adicionales y una nueva suite.
La cobertura porcentual disminuyó mientras aumentó la cantidad de código medido.

## Verificaciones complementarias

- Compilación de producción con Vite: exitosa.
- Tiempo de compilación: 6.73 segundos.
- Contraste: 25 de 25 combinaciones evaluadas aprobadas.

## Reproducción

Desde el directorio frontend:

    npm test
    npm test -- --coverage
    npm run build
    npm run contraste

## Evidencias

- [Reporte JSON actualizado](coverage-summary.json)
- [Medición histórica](../RESUMEN.md)

## Limitaciones

La cobertura corresponde a las pruebas Jest y no representa
la validación completa de todos los flujos del sistema.

Las pruebas Playwright no se repitieron después del rediseño.

No se establece un porcentaje mínimo de cobertura en la
consigna académica del Sprint 2.

## Conclusión

Se dispone de pruebas automatizadas exitosas con Jest y un
reporte de cobertura actualizado, cumpliendo el entregable
académico correspondiente sin afirmar una cobertura integral.
