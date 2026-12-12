# Asistente Raíz Andina · Requisitos

| ID | Criterio de aceptación |
|---|---|
| CHAT-01 | Invitados y clientes escriben en español. El asistente interpreta búsquedas, precios, disponibilidad, categorías y preguntas de seguimiento o pide aclaración. |
| CHAT-02 | Las respuestas de catálogo, sedes y horarios proceden de sus servicios públicos. El cliente ve disponibilidad, descripción, imagen y precio por sede cuando existen. |
| CHAT-03 | Las recomendaciones de uno o varios platos usan las cantidades y precios vigentes. Si hay presupuesto y grupo, el total debe caber y cubrir la cantidad solicitada. |
| CHAT-04 | El asistente orienta sobre Carta, Reservas, Takeaway y los métodos en línea. Ante dudas de alérgenos dirige a la sede para confirmar la información. |
| CHAT-05 | La interfaz flotante incluye teclado, bienvenida, estado de carga, historial temporal, reinicio, minimizar, cerrar y tarjetas adaptables. Está limitada a rutas públicas elegibles y usuarios invitados o Cliente. |
| CHAT-06 | Solo se aceptan herramientas de lectura explícitas. La aplicación valida mensajes y parámetros, rechaza solicitudes sensibles y nunca entrega al proveedor tokens del sistema, sesiones o datos de órdenes. |
| CHAT-07 | El servicio nace desactivado. Cada conversación tiene identificador aleatorio y TTL. Hay límites por origen y globales, control de repetición y tiempo de espera. |
| CHAT-08 | El contrato OpenAPI documenta activación, errores y límites. Una caída del proveedor o Valkey afecta solo al asistente. |
| CHAT-09 | Son obligatorias las pruebas aisladas con un proveedor simulado y las comprobaciones de Clean Architecture. |

Fuera de alcance: mutaciones de pedidos, pagos o reservas, gestión de usuarios, acceso privado, comandos, SQL, RAG, memoria permanente, nuevas dependencias e infraestructura. No se infieren ingredientes ni garantías dietarias a partir de descripciones.


## Conversación y redacción fundamentada

- Ante saludo, agradecimiento, despedida o consulta ininteligible, el invitado recibe una respuesta breve en español sin ejecutar herramientas de datos.
- Preguntas libres sobre el negocio utilizan herramientas autorizadas según la intención. Una pregunta por Yape responde directamente sobre pagos. Se comprueban expresiones coloquiales, errores ortográficos y seguimientos como «algo más barato».
- Las recomendaciones reutilizan la sede y los límites confirmados en el contexto estructurado. La combinación debe respetar presupuesto y personas. Una opción «más barata» debe ser estrictamente inferior al último total o explicar que no se encontró.
- Verificar con Groq simulado que ninguna redacción altera los hechos, llama herramientas de escritura o genera más de tres solicitudes ni dos herramientas por turno. Mantener HTTP y diagnóstico 503 existentes.

## Conversación generativa

- El modelo recibe el mensaje actual minimizado y, si el turno contiene una referencia pertinente, contexto estructurado autorizado sin intercambios previos íntegros. El mensaje actual determina el tema. Solo un seguimiento explícito reutiliza restricciones de negocio anteriores.
- El asistente muestra la respuesta generada y validada. Las herramientas retornan datos públicos vinculados a su llamada. El texto fijo se reserva para rechazos de seguridad, carga inválida o recuperación puntual.
- Los límites por conversación, origen y proveedor siguen activos. Repetir una consulta en otra conversación del mismo origen no debe activar el control de duplicados.

## Integración pública en vivo

- CHAT-02 usa la misma carta agrupada por sede que consume el cliente y respeta visibilidad, disponibilidad, precio y fotos publicados.
- Las consultas resuelven nombres y direcciones de sedes, categorías y datos de productos vigentes. El estado de una reserva no se infiere: se consulta disponibilidad pública con los parámetros requeridos.
- En el entorno aislado los datos se leen mediante GET de lista cerrada contra el backend habitual. Las pruebas que cambian datos usan exclusivamente la base de pruebas.
- Deben distinguirse resultados vacíos, datos faltantes y fuente indisponible. Los contratos autenticados se mantienen fuera del asistente.

### Indicadores de portada

El chatbot debe utilizar el distintivo público MAS_VENDIDO de la carta activa de la sede, con su período móvil vigente. Debe distinguirlo del recomendado de hoy, las valoraciones públicas y los favoritos personales. No expondrá agregados de ventas, ingresos ni reportes administrativos.

## Controles de auditoría

A1–A4 y M1–M3: admisión sin espera, cuotas atómicas, serialización por conversación, recuperación acotada de Groq, hechos públicos verificables y minimización del historial. El origen lo resuelve el mecanismo confiable existente.

## Cierre y preparación k6

El cierre cubre fechas válidas en tres formatos, privacidad de datos declarados, respuestas de solo lectura, degradación con hechos y cuotas justas. Las pruebas k6 usarán únicamente un entorno aislado y Groq HTTP simulado.

- Aceptar fechas de calendario válidas en formato ISO, día-mes-año y día/mes/año. Conservar el filtrado de teléfonos, documentos y datos de contacto declarados.
- Conservar los hechos verificados tras una segunda llamada inválida. Las respuestas orientan hacia las interfaces vigentes y no confirman escrituras.
- Medir p50, p95, p99, solicitudes por segundo y 429 esperados por separado. Los objetivos iniciales son menos de 1 % de errores inesperados y p95 menor de 2 s bajo demanda normal.
- Comprobar hasta cuatro cupos globales y dos por proceso. Bajo tráfico concurrente debe continuar la operación transaccional aislada y recuperarse el chatbot tras restablecer el proveedor.
- Comprobar continuidad de sesión entre réplicas y separación de visitantes. El ensayo usa Redis y datos aislados y excluye los servicios publicados.

### Interpretación de las evidencias de carga

El ensayo de IP fija debe incluir un visitante de control con otra IP durante el abuso. Los HTTP 429 del atacante se registran como protección esperada y el rechazo del visitante de control incumple el criterio de equidad. Las latencias de HTTP 200 y 429 se interpretan por separado. La resistencia a sobrecarga se limita a los niveles que cumplieron los umbrales y no equivale a conversaciones atendidas en simultáneo.

### Equidad del servicio

La admisión debe proteger, de forma independiente, turnos del chatbot y llamadas al proveedor. Un origen dispone de hasta la mitad de la cuota por minuto y un cuarto de la diaria, respetando la cuota global, el límite existente por conversación y los límites de una ventana de capacidad mínima. Al agotar su asignación, otro origen con presupuesto global libre debe poder completar un turno. La aceptación se valida con proveedor simulado y dos orígenes independientes.

## Recomendaciones por presupuesto y preferencias

La recomendación usa el catálogo público de la sede y respeta el presupuesto máximo, el número de personas, los criterios explícitos y los productos disponibles. Presenta hasta tres alternativas independientes con cantidades, subtotales, total y saldo. Las categorías se resuelven por los nombres publicados.

## Activación en producción

CHAT-OPS-01. Habilitar el asistente para visitantes y clientes en el dominio oficial con el modelo vigente y la referencia SecureString de Groq. La verificación pública consulta solo el estado, sin enviar conversaciones.

CHAT-OPS-02. Un cambio exclusivo de configuración actualiza la tarea web mediante CI/CD y conserva el digest, la infraestructura, el esquema y Cloudflare Pages. Una verificación fallida restaura la revisión web previa.
