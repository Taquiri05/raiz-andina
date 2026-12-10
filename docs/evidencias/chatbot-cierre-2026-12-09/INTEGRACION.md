# Plan de integración del chatbot

## Estado comprobado

`raiz-andina-ordenado` está en `sprint3/despliegue` y `raiz-andina-chatbot` en `sprint3/chatbot-groq`. Ambos comparten el HEAD `71aa1f784654877c7fbfb31cb77d9efa3c8e9b88`, confirmado también en GitHub para la rama de destino. Los **68 archivos pendientes** del worktree habitual coinciden con el respaldo por SHA-256.

Los 68 archivos figuran también en el worktree del chatbot. **66 coinciden byte a byte**. Los dos compartidos con contenido distinto son `backend/tests/integration/test_swagger.py` y `docs/openapi/openapi.json`. Al comparar las versiones actuales entre worktrees:

- `test_swagger.py` añade únicamente las entradas GET `/api/chatbot/estado` y POST `/api/chatbot/conversacion`.
- El JSON de OpenAPI conserva las **127 rutas anteriores con sus operaciones idénticas**. Las únicas incorporaciones son esas dos rutas y la etiqueta global `Chatbot`. Los componentes y demás campos superiores coinciden.
- `backend/app/__init__.py`, `backend/config.py`, `backend/.env.example` y `frontend/src/App.jsx` son puntos de composición exclusivos del cambio del chatbot en la comparación. Registrar el blueprint y el widget con adiciones focalizadas. Mantener la función desactivada por defecto y conservar `backend/.env.example` solo con nombres de configuración y valores de ejemplo. El archivo real de entorno queda fuera.

El inventario CSV identifica cada ruta y su tratamiento. La revisión se hizo sobre el estado actual sin aplicar el parche en el worktree habitual. [Manifiesto por archivo](inventario-publicacion.csv) · [Base común en GitHub](https://github.com/Taquiri05/raiz-andina/commit/71aa1f784654877c7fbfb31cb77d9efa3c8e9b88)

## Secuencia para la integración autorizada

1. **Asegurar el destino.** Comprobar de nuevo la punta remota, la rama, el índice y los SHA-256 de los 68 archivos. Usar una zona de integración aislada y escribir allí un inventario antes de aplicar el delta. Conservar como referencia el respaldo local `respaldo-cierre-8oaip57l/habitual.json`. Cualquier cambio posterior en un archivo compartido exige revisar el hunk sobre el estado más reciente.
2. **Incorporar el delta de producto y validación.** Añadir `backend/app/modules/chatbot/`, `frontend/src/components/chatbot/`, sus pruebas pytest y Jest, la documentación `.kiro/specs/chatbot/` y `docs/chatbot.md`. Incorporar las adiciones en los cuatro archivos de composición. Conservar los 66 archivos comunes tal como están en el destino. En particular, `backend/tests/aislamiento.py` y `backend/tests/pasarela_e2e.py` ya forman parte de los cambios previos del entorno habitual.
3. **Incorporar el contrato público.** Añadir los YAML de `backend/docs/openapi/chatbot/` y la etiqueta de `plantilla.yml`. Agregar las dos entradas al inventario de pruebas Swagger existente y regenerar el JSON mediante `backend/scripts/exportar_openapi.py`. Comparar por ruta y método frente al destino antes del cambio. Exigir que solo se añadan las dos rutas del chatbot y que los contratos anteriores y sus esquemas sigan intactos.
4. **Conservar las evidencias por separado del producto.** Mantener el paquete de 19 corridas, el historial Locust, sus resultados fallidos y los guiones k6 de reproducción. `backend/tests/carga_chatbot/` contiene simuladores y datos sintéticos de ensayo. Puede conservarse en el área de pruebas o entregarse junto con los artefactos académicos, fuera de las imágenes publicadas. Conservar la evidencia original y su inventario SHA-256. El Dockerfile actual del backend copia la aplicación, migraciones, OpenAPI y archivos operativos explícitos. No incorpora el árbol de pruebas.
5. **Excluir material temporal y privado.** Dejar fuera archivos `.env` reales, claves de Groq, credenciales y tokens de pago, copias de MySQL, bases SQLite de pruebas, respaldos privados, archivos de arranque y PID de `vista/`, entornos virtuales, dependencias instaladas y registros temporales. El lanzador local independiente pertenece a `vista/`. El conjunto de producto incorpora código y especificaciones, con una lista explícita de archivos y sin copiar el worktree completo.
6. **Verificar el candidato.** En el entorno aislado, comprobar hashes de los 66 archivos comunes y revisar el delta aditivo de los otros dos. Validar OpenAPI, arquitectura, pruebas dirigidas del chatbot con proveedores simulados, las pruebas del widget y la compilación de frontend. Verificar el arranque con el chatbot deshabilitado y habilitado con un proveedor simulado. En el destino real, cualquier activación requerirá una autorización posterior y la comprobación operativa del proxy confiable y de Valkey compartido.
7. **Aprobación de la integración.** Presentar el inventario del candidato y el resultado de sus pruebas antes de aplicar cambios a `sprint3/despliegue`. El commit, la integración Git y la publicación quedan para autorización posterior.

## Resultado de esta revisión

El chequeo identifica dos archivos compartidos con diferencias aditivas y conserva la semántica previa de OpenAPI. No se ejecutó una integración en el destino. Ambas ramas permanecen en el SHA de partida, con su trabajo local conservado.
