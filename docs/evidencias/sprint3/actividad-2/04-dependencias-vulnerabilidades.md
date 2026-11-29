# Sprint 3 · Actividad 2.4 · Dependencias y vulnerabilidades

**29 de noviembre de 2026 · Lima**

## Python

Se consultó la API JSON pública de PyPI para las versiones instaladas del árbol de producción y pruebas. Se agruparon los registros PYSEC y GHSA alias de un mismo CVE. La consulta inicial identificó nueve avisos únicos en producción y uno de pytest. Las consultas a las seis versiones nuevas no devolvieron avisos activos para esas versiones exactas. La auditoría posterior con pip-audit sobre los manifiestos resueltos confirmó cero avisos para ambos alcances. [Base de avisos de PyPA](https://github.com/pypa/advisory-database) · [API JSON de PyPI](https://docs.pypi.org/api/json/)

| Paquete | Antes | Declarado | Avisos de la versión anterior |
| --- | --- | --- | --- |
| Flask | 3.1.0 | 3.1.3 | CVE-2025-47278 y CVE-2026-27205. [Aviso de Flask para 3.1.1](https://github.com/pallets/flask/security/advisories/GHSA-4grg-w6v8-c28g) · [Aviso de Flask para 3.1.3](https://github.com/pallets/flask/security/advisories/GHSA-68rp-wp8r-4726) |
| Flask-CORS | 5.0.0 | 6.0.2 | CVE-2024-6839, CVE-2024-6844 y CVE-2024-6866. [Base de avisos de Flask-CORS](https://github.com/corydolphin/flask-cors/security/advisories) |
| Marshmallow | 3.22.0 | 3.26.2 | CVE-2025-68480. [Aviso oficial](https://github.com/marshmallow-code/marshmallow/security/advisories/GHSA-428g-f7cq-pgp5) |
| python-dotenv | 1.0.1 | 1.2.2 | CVE-2026-28684. [Aviso oficial](https://github.com/theskumar/python-dotenv/security/advisories/GHSA-mf9w-mj56-hr94) |
| Requests | 2.32.3 | 2.33.0 | CVE-2024-47081 y CVE-2026-25645. El primer arreglo llegó en 2.32.4 y el segundo en 2.33.0. [Aviso de netrc](https://github.com/psf/requests/security/advisories/GHSA-9hjg-9r4m-mvj7) · [Aviso de archivos temporales](https://github.com/psf/requests/security/advisories/GHSA-gc5v-m9x4-r6x2) |
| pytest | 8.3.4 | 9.0.3, solo desarrollo | CVE-2025-71176. El cambio de versión mayor cubre el umbral corregido. [Aviso publicado](https://github.com/advisories/GHSA-6w46-j5rx-g56g) |

La consulta no devolvió avisos activos para Gunicorn 23.0.0. El upstream ya retiró el soporte de esa versión. Se conserva el pin hasta validar un cambio de Gunicorn con gthread y Socket.IO dentro de la imagen. También quedaron fijadas las versiones verificadas de Werkzeug, PyJWT, PyMySQL, Redis, SQLAlchemy, Alembic, Flask-SocketIO, python-engineio, python-socketio, RQ y rq-scheduler. Se separaron pytest, pytest-cov y fakeredis del manifiesto de la imagen. [Política de soporte de Gunicorn](https://github.com/benoitc/gunicorn/security)

Tras la autorización expresa se instaló el árbol actualizado en `backend/venv/sprint3-cierre-20261129`. `pip check` aprobó en ese entorno y durante la construcción del backend Linux. `pip-audit` 2.10.1 se ejecutó desde un entorno separado. Revisó 66 paquetes de producción y 81 de desarrollo, con cero avisos y salida 0 en ambos. Los informes JSON se guardaron en `backend/venv/sprint3-audit-20261129`.

La regresión detectó una incompatibilidad entre Flask 3.1.3 y Flask-SocketIO 5.4.1. Esta versión de Socket.IO intenta asignar `RequestContext.session` durante los eventos, y Flask 3.1.3 eliminó el setter. El upstream corrigió el manejo de sesiones en Flask-SocketIO 5.6.1 (MIT). Tras la autorización, se actualizó el pin en requirements.txt y se verificó 5.6.1 en el entorno aislado con Flask 3.1.3. Se conservaron python-socketio 5.18.1 y python-engineio 4.15.1 porque satisfacen los requisitos. pip check pasó. Los 39 casos pytest y 12 casos Playwright antes fallidos aprobaron con la versión actualizada. Las cifras de pip-audit documentadas arriba corresponden a la auditoría previa de los manifiestos. [pip-audit 2.10.1](https://pypi.org/project/pip-audit/2.10.1/) · [Historial de Flask-SocketIO](https://github.com/miguelgrinberg/Flask-SocketIO/blob/main/CHANGES.md)

## NPM

| Alcance | Inicial | Lockfile final |
| --- | ---: | ---: |
| Todas las dependencias | 17 (5 altas y 12 moderadas) | 10 moderadas |
| Producción | 0 | 0 |

`npm audit fix --package-lock-only --ignore-scripts` aplicó las correcciones compatibles. Las versiones corregidas incluyen Vite 6.4.3 → 6.4.6, PostCSS 8.5.15 → 8.5.34, browserslist 4.28.4 → 4.29.6, baseline-browser-mapping 2.10.38 → 2.11.40, nanoid 3.3.15 → 3.3.20, postcss-selector-parser 6.1.4 → 6.1.6 y source-map-js 1.2.1 → 1.2.4. También se actualizaron caniuse-lite, electron-to-chromium, node-releases y update-browserslist-db al resolver el árbol. React Router DOM 7.18.7, Zod 4.6.7 y Jest 30.2.0 conservan sus versiones.

Las 10 entradas restantes corresponden a la propagación de dos avisos transitivos de Jest. npm propone retroceder a Jest 29.7.0. Se conserva Jest 30 y la cobertura de pruebas. Las excepciones autorizadas en CI son:

| Aviso | Alcance, mitigación y revisión |
| --- | --- |
| GHSA-3g3m-2fjr-6pw4 en glob | El recorrido de archivos puede seguir después del tiempo de cancelación. Está en el árbol de pruebas. Mantener CI con permisos de lectura y sin secretos para ese job. Revisar cuando Jest admita una versión corregida en sus rangos. [Aviso](https://github.com/advisories/GHSA-3g3m-2fjr-6pw4) |
| GHSA-g3hv-75wg-m249 en minimatch | El análisis de patrones puede consumir recursos en desarrollo. Los patrones de prueba del repositorio están versionados. Mantener la excepción solo mientras Jest 30 requiera el árbol afectado y retirar al resolver una versión corregida. [Aviso](https://github.com/advisories/GHSA-g3hv-75wg-m249) |

`npm audit --omit=dev` pasó con el lockfile actualizado. `npm audit` completo devolvió código 1 por los avisos permitidos. El script de CI devolvió 0 al verificar que eran exactamente los IDs conocidos y de severidad moderada. `npm ci` reinstaló 658 paquetes en Windows desde el lockfile corregido. Jest pasó 190 casos en 20 suites. Vite 6.4.6 compiló los perfiles local y público. La puerta de auditoría validó los dos avisos conocidos después de la instalación.

## Controles en CI

`security-audit` es una dependencia de `ci-ok`. Ejecuta pip-audit en producción y desarrollo. Comprueba npm de producción sin excepciones y exige que cualquier aviso de desarrollo pertenezca a los dos documentados arriba. Los fallos del registro también bloquean el control. Se mantuvieron los jobs de pruebas y se añadió `pip check` al backend. El workflow remoto está pendiente de ejecución.

Archivos de este paso: `backend/requirements.txt`, `backend/requirements-dev.txt`, `backend/constraints.txt`, `frontend/package-lock.json`, `frontend/package.json`, `frontend/scripts/auditar-dependencias.mjs` y `.github/workflows/ci.yml`. Las regresiones locales se consolidan en [la validación final](08-validacion-final.md).
