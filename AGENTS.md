# Raíz Andina — instrucciones de trabajo

## Contexto y línea base

- Proyecto académico UNSCH: sistema multisede de pedidos y reservas de restaurante.
- Stack: Flask, SQLAlchemy, Alembic, Flask-SocketIO y RQ; MySQL 8 en desarrollo; React, Vite y Tailwind 3; pytest y Playwright.
- Antes de ejecutar comandos de proyecto, consultar los comandos reales en `package.json`, `README.md` y `backend/scripts/README.md`.
- Línea base declarada: 2289 pruebas `pytest`, 13 pruebas de arquitectura (`backend/tests/architecture`), 184 pruebas Jest del frontend, `npm run build` correcto y 172 Playwright sin `@mp` en local contra `raiz_andina_e2e` y, en CI, 171 y 1 omitida (sin credenciales de Cloudinary).
- Cobertura de líneas del backend ([evidencia](docs/evidencias/cobertura-backend/RESUMEN.md)): 95,55 % provisional el 26/11/2026 (2289 casos y 3 errores), frente a 94,96 % en la última corrida exitosa de cobertura, del 24/11/2026.

## Metodología y control

- Seguir Scrum adaptado y SDD; actualizar `.kiro/specs` y `docs/` junto con el código cuando corresponda.
- Trabajar por puntos de control (PC1, PC2, ...): detenerse en cada uno, entregar informe y esperar la confirmación explícita del usuario («aprobado») antes de continuar.
- Ante una contradicción con el prompt o una condición de parada, detenerse y reportarla; no avanzar sin confirmación.

## Arquitectura y código

- Mantener Clean Architecture por módulo: `backend/app/modules/<modulo>/{domain,application,infrastructure,presentation}`.
- Las pruebas de arquitectura deben pasar con `legacy_exceptions.py` vacío.
- Emitir eventos solo después del commit de la transacción.
- Para código nuevo, los errores tienen el formato `{"error": "...", "codigo": "..."}`.
- Horas visibles: formato de 12 horas, Lima; usar el helper único del frontend y el reloj único `America/Lima` en backend.

## Git, cambios y dependencias

- Nunca hacer `push`.
- Solo realizar commits locales autorizados; mensajes en español siguiendo el estilo de `git log` y sin líneas `Co-Authored-By` de Claude.
- Al cierre de Fase 3, el historial se reagrupará por sprint con fechas reales.
- Dependencias nuevas: proponer nombre, versión y licencia; no instalarlas hasta aprobación explícita.

## Secretos y datos

- Nunca abrir, imprimir, copiar ni modificar `backend/.env` ni credenciales de MySQL.
- Nunca exponer contraseñas, claves, tokens o cadenas de conexión en salidas, reportes, documentación, commits o capturas.
- Variables nuevas: únicamente en `.env.example`, usando marcadores; nunca incluir contraseñas ni RUC en documentación.
- `raiz_andina_dev` es la base de desarrollo del estudiante: nunca usarla para semillas ni pruebas.
- Los E2E usan exclusivamente `raiz_andina_e2e` y su mecanismo existente `DB_NAME_OVERRIDE`; no usar `raiz_andina_verif`.

## Migraciones y pruebas

- Antes de iniciar sesion automaticamente, sembrar o capturar pantallas para E2E, el procedimiento debe consultar GET /api/health y exigir exactamente database = raiz_andina_e2e; si falta o no coincide, debe abortar antes de autenticar o escribir. La guarda directa SELECT DATABASE() de scripts de siembra se conserva como segunda barrera.
- Crear migraciones solo si el prompt las prevé; deben ser aditivas, incluir downgrade y aplicarse únicamente con aprobación explícita del usuario.
- Orden de bloqueos: primero PAGO, luego PEDIDO.
- Ante una falla intermitente de `paso21-fidelizacion`, escenario 3 de lista de espera o `accesibilidad.spec.js:122`, conservar evidencia antes de repetirla y reportarla por separado.

## Entregables

- Los comandos para el usuario deben estar en PowerShell, en un único bloque, sin secretos ni redirecciones `>` o `<`.
- En PowerShell la ruta del repositorio contiene espacios: no pasarla como argumento a `Start-Process`; usar `Start-Job` con `ScriptBlock` y `Set-Location`, o `-WorkingDirectory`.
- Actualmente se trabaja en Fase 3 (Incremento). El siguiente trabajo previsto es Paso 27: dashboard y reportes (HU-49 y HU-50); luego bloque visual V1–V3 y cierre de Fase 3.
