# Asistente Raíz Andina

La configuración está desactivada por defecto. Para activar una ejecución autorizada, define `CHATBOT_ENABLED=1`, `GROQ_MODEL=openai/gpt-oss-20b` y tu `GROQ_API_KEY` en el entorno **del proceso Flask**, en una terminal privada, o configura personalmente esas variables en el `backend/.env` privado del worktree. No añadas la clave al frontend, a archivos de ejemplo, a capturas ni a Git.

La demostración aislada no consume la cuota de Groq. La validación con una clave real queda a cargo del usuario. Configura un proyecto de Groq con el plan gratuito de tu cuenta y comprueba sus límites antes de activar un entorno compartido. Los controles locales son presupuestos conservadores de solicitudes, no topes contables de facturación externa.

- Consulta, disponibilidad y respuesta usan los contratos públicos de Menú y Sedes.
- La recomendación suma precios unitarios vigentes y conserva el presupuesto y el número de personas durante el contexto temporal. La disponibilidad puede cambiar entre la conversación y el checkout.
- Las descripciones provienen del catálogo. No hay un registro estructurado de ingredientes o alérgenos en Productos.
- Los mensajes se filtran antes de enviarse. Evita escribir información personal. El filtrado no puede identificar todos los datos privados posibles en texto libre.

[Requisitos](../.kiro/specs/chatbot/requirements.md) · [Diseño y diagramas](../.kiro/specs/chatbot/design.md) · [Tareas](../.kiro/specs/chatbot/tasks.md)


## Vista local y evidencia

- [Vista aislada](http://127.0.0.1:5176/) y [estado del asistente](http://127.0.0.1:5006/api/chatbot/estado). Elige Sede 1 y abre el botón «Asistente Raíz Andina».
- La vista utiliza un intérprete simulado y una copia en memoria del catálogo público visible al iniciarla. El catálogo y las fotos conservan los datos y URL públicos existentes. La vista bloquea escrituras fuera de la ruta de conversación.
- Pasaron 103 pruebas pytest dirigidas, incluidas arquitectura y regresiones de pagos, Takeaway y reservas. Pasaron 194 pruebas Jest en 21 suites y se compiló el frontend con Vite. Chromium verificó apertura, recomendación, minimización y nueva conversación a 1440×900 y 360×760 con la red externa bloqueada.
- El modo de prueba no configura un proveedor de pagos. La vista aislada no lee la configuración habitual ni se conecta a MySQL. El frontend habitual sigue en el puerto 5173 y su API en 5000.
- En un despliegue detrás de un proxy, la cuota por origen usa la dirección que Flask considera confiable. Si todas las solicitudes llegan con la dirección del proxy, compartirán cuota hasta validar la topología de proxies confiables. El límite global se conserva.
