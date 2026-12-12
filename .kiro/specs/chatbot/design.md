# Asistente Raíz Andina · Diseño

```mermaid
flowchart LR
  UI[Widget React] --> API[Blueprint Flask]
  API --> Caso[Caso de uso]
  Caso --> Reglas[Reglas de dominio]
  Caso --> PuertoIA[Puerto de interpretación]
  Caso --> PuertoDatos[Puerto de catálogo público]
  API --> Redis[Valkey o Redis existente]
  PuertoIA -.-> Groq[Adaptador HTTP Groq]
  PuertoDatos -.-> Modulos[Servicios públicos de Menú y Sedes]
```

```mermaid
sequenceDiagram
  actor Cliente
  participant UI as Widget
  participant API as Flask
  participant R as Redis
  participant IA as Groq
  participant C as Catálogo
  Cliente->>UI: Escribe una consulta
  UI->>API: Mensaje, sede y conversación
  API->>R: Aplica cuota y recupera contexto temporal
  API->>IA: Texto filtrado, contexto y herramientas opcionales
  IA-->>API: Respuesta directa o solicitud de herramienta
  opt Herramienta autorizada y necesaria
    API->>API: Valida parámetros
    API->>C: Consulta hechos públicos y calcula resultados
    C-->>API: Datos vigentes
    API->>IA: Entrega el resultado verificado para redactar
    IA-->>API: Respuesta natural basada en el resultado
  end
  API->>R: Guarda únicamente estado estructurado
  API-->>UI: Respuesta validada y tarjetas verificadas
```

- **CHAT-01–04.** Groq puede responder directamente o proponer una herramienta local. El servidor valida el texto generado, contrasta importes y medios de pago con los hechos del turno y presenta la respuesta aprobada. Las tarjetas y los totales se generan con datos de los servicios.
- **CHAT-05.** Widget aislado montado en el layout público en rutas elegibles. Mantiene la conversación en memoria y se desactiva al cambiar de sede. Las tarjetas muestran datos verificados y los enlaces internos son fijos.
- **CHAT-06.** El servidor descarta patrones sensibles antes de llamar al proveedor, acepta solo campos e intenciones previstos y nunca entrega cabeceras, sesiones o credenciales de Raíz Andina a Groq. La lista de herramientas no contiene acciones de escritura. Las respuestas se renderizan como texto React. El filtro de texto libre mitiga la exposición accidental y no es garantía de detección de todos los datos personales.
- **CHAT-07–08.** Hasta tres peticiones a Groq y dos herramientas secuenciales por turno y un presupuesto temporal compartido. Las llamadas reales al proveedor tienen un contador global independiente con los topes por minuto y día ya configurados. Modelo configurable con `openai/gpt-oss-20b` por defecto. Almacenamiento distribuido, cuota por origen y global, control de repetición, errores 429 y 503 y límites conservadores configurables. El adaptador reutiliza Requests y restringe el destino a la API de Groq, sin herramientas remotas.
- **CHAT-09.** Unitarias de reglas y aplicación, integración Flask con Redis falso y proveedor falso, comprobación de arquitectura, build y prueba visual aislada. No se usa la base local de desarrollo para las pruebas.

Referencias oficiales: [Herramientas](https://console.groq.com/docs/tool-use/overview), [GPT OSS 20B](https://console.groq.com/docs/model/openai/gpt-oss-20b), [límites](https://console.groq.com/docs/rate-limits).


### Diagnóstico de respuestas HTTP 503

Se conserva el contrato público de CHAT-07. La ruta emite un evento estructurado `chatbot.fallo_503` correlacionado con el `X-Request-ID` generado por el servidor. La infraestructura clasifica los fallos y devuelve metadatos tipados a la ruta junto con la excepción del puerto. Se distinguen estado HTTP de Groq, timeout, transporte, respuesta inválida, herramienta inválida e indisponibilidad de Redis. Para Redis se registra la operación fallida. Códigos y motivos de finalización del proveedor se limitan a valores conocidos. El evento excluye texto de usuario, contexto, identificadores de conversación, direcciones, cabeceras, cuerpos externos y secretos.


## Flujo generativo con consultas sucesivas

En un seguimiento, la primera solicitud incluye únicamente el estado estructurado pertinente. Una pregunta independiente empieza con su mensaje y sede, sin heredar el tema anterior. En ambos casos ofrece herramientas opcionales. Si el modelo pide una herramienta, la aplicación verifica la selección y construye un resultado público reducido. Las continuaciones usan los roles `assistant` y `tool` de Chat Completions con el identificador original. La primera continuación puede solicitar una segunda herramienta. La última solo permite redactar. La respuesta libre se verifica antes de mostrarse. El backend entrega por separado tarjetas y totales de los servicios. La sesión efímera de Redis conserva sede de interfaz, sede mencionada, último plato público, tema y datos de recomendación cuando aplican. No conserva el historial textual. Se excluyen del contexto identificadores, datos privados y texto rechazado.

La ventana por conversación y el control de repetición breve operan por identificador. El origen y el servicio conservan topes globales. Solo el adaptador consume cuota de Groq cuando se dispone a llamar al proveedor.

## Fuentes públicas

El puerto de catálogo utiliza Carta agrupada, Sedes, Recomendado del día y Disponibilidad de Reservas. En el monolito usa sus casos de uso y en la vista local aislada usa los mismos contratos HTTP públicos en loopback. No replica catálogo ni datos operativos. Hereda la caché e invalidación de Carta, sin una caché adicional.

El modelo puede consultar hasta dos herramientas secuenciales, con tres solicitudes como máximo y una sola ventana temporal. Se limita el resultado de carta al índice compacto de la sede, y las tarjetas de resultados a seis. Se validan referencias a sede, presencia de productos y datos relevantes antes de entregar la respuesta. El mecanismo de diagnóstico por identificador se conserva.

```mermaid
flowchart LR
  Chat[Aplicación chatbot] --> Puerto[Puerto de información pública]
  Puerto --> Módulos[Carta, Sedes y Disponibilidad en el monolito]
  Puerto --> Local[GET en loopback para la vista aislada]
  Local --> Módulos
  Chat --> Groq[Puerto de conversación]
```


| Área | Contrato o límite |
|---|---|
| Menú | `GET /api/categorias?sede_id` es la fuente canónica agrupada. `GET /api/platillos` y `GET /api/recomendado-del-dia?sede_id` siguen disponibles como lecturas públicas. |
| Sedes | `GET /api/sedes` ofrece sedes activas, nombres, direcciones y horarios. Las referencias se confrontan con esos valores, independientemente de la sede inicialmente seleccionada. |
| Reservas | `GET /api/reservas/disponibilidad` valida sede, fecha, hora, ocasión y comensales. La capacidad se comprueba a través de la disponibilidad. El padrón completo de mesas requiere personal autorizado. |
| Pedidos, Takeaway y pagos | Orientación pública sobre delivery, recojo, seguimiento y medios vigentes. No se consultan pedidos ni comprobantes individuales y no se ejecutan operaciones. |
| Fidelización y promociones | Los catálogos de fidelización, cupones, descuentos personales y reportes requieren autenticación. No hay contrato anónimo de promociones generales identificado. |
| Ingredientes y dietas | El resultado utiliza las descripciones publicadas. No hay un campo estructurado de ingredientes ni certificación de alérgenos. |

La verificación local de Sede 1 comparó nueve categorías y ocho productos. El índice público reducido de ocho productos ocupó 705 bytes UTF-8 al serializarse sin espacios. La estrategia escogida entrega ese índice mediante la herramienta de carta, no en cada mensaje. El tamaño medido corresponde a bytes, no a consumo real de tokens de Groq. El catálogo es consultado nuevamente para cada operación.

### Popularidad y destacados públicos

La portada consume la carta agrupada y lee su distintivo virtual MAS_VENDIDO. El adaptador del chatbot proyecta ese mismo distintivo, tanto en memoria de aplicación como mediante el GET público de la vista aislada. Menú calcula el ganador con su colaboración existente con Reportes, en una ventana de 30 días que incluye la fecha de corte local de Lima. El chatbot no ejecuta ni reproduce ese cálculo. El recomendado del día mantiene su contrato público independiente. Las valoraciones de un plato son públicas; favoritos y calificaciones propias requieren autenticación. Las tarjetas que solo completan el carrusel no tienen un indicador comercial.

## Controles de auditoría

Aislamiento por proceso y Redis compartido con arrendamientos de propietario y TTL. WATCH/MULTI admite y actualiza únicamente operaciones válidas. Circuito Groq por proceso con sonda única; no se promete aislamiento completo de ocho hilos compartidos. Se separan sede de interfaz y sede mencionada. Los hechos comerciales se representan mediante resultados autorizados, nunca mediante afirmaciones libres sin validar.


### A1 y M3 · Capacidad y protección del proveedor

- Dos turnos activos como máximo por proceso web, admisión inmediata y cuatro arrendamientos globales de 25 segundos por servicio en Redis. Una conversación activa tiene un único propietario. Solo el propietario vigente puede guardar o liberar sus claves. Una expiración anómala recupera capacidad, aunque un proceso bloqueado hasta después del TTL puede seguir usando su cupo local hasta regresar.
- El circuito de Groq por proceso abre tras tres fallos consecutivos de transporte o del proveedor y permite una única sonda después de 20 segundos. Los errores HTTP 429 siguen siendo límites del proveedor. No hay reintentos automáticos.
- Hasta tres llamadas y una ventana monotónica que usa el timeout ya configurado (7 segundos de forma predeterminada). Cada conexión y lectura se ajustan al tiempo restante. Requests tiene timeouts de conexión e inactividad de lectura, no un temporizador de cancelación ajeno al transporte para DNS o respuestas que gotean. La protección limita turnos admitidos, no garantiza el aislamiento de la cola HTTP de los ocho hilos compartidos.
- Presupuesto de entrada de 24 000 bytes UTF-8 acumulados con margen por envoltura como cota conservadora, no conteo exacto de tokens de Groq. Salida reservada por adelantado, como máximo tres veces el tope configurado por llamada (768 tokens con el valor predeterminado). Si falla la redacción posterior, se conserva el resultado público y se registra la categoría con X-Request-ID.
- Los hechos se insertan desde el servidor en el marcador del modelo. El modelo elige la herramienta y puede añadir una introducción o cierre neutral. Las respuestas sociales tienen vocabulario acotado para que no introduzcan afirmaciones comerciales. El filtro de datos personales e instrucciones indirectas es heurístico.

### M4 · Activación futura en AWS

La bandera `CHATBOT_ENABLED` está desactivada por defecto. Inyectar `GROQ_API_KEY` solo en las tareas web desde una referencia de Parameter Store autorizada. Verificar DNS y salida HTTPS controlada hacia `api.groq.com`, el origen de Pages, CORS y la ruta API sin caché. Mantener los CIDR confiables del salto ALB y la sobreescritura de la cabecera de IP en CloudFront. Compartir el mismo endpoint Valkey TLS entre réplicas del mismo entorno; no compartir namespace con otros entornos. Verificar escala horizontal y la presión de Valkey con la configuración real. Monitorizar latencia, 429 y 503 por ruta, evento de degradación, apertura del circuito y latencias transaccionales por separado. Apagar la bandera y renovar tareas web para desactivar solo el asistente. No se ha comprobado esa configuración en AWS.

### M5 · Inventario y plan de integración

Ambos worktrees parten de `71aa1f7`. Antes de esta corrección, el entorno habitual tenía 68 rutas pendientes y el chatbot tenía 102. Las 68 estaban copiadas en el chatbot. De las rutas compartidas solo difería `docs/openapi/openapi.json`, con las rutas de chatbot incorporadas. Las rutas exclusivas ya existentes corresponden al módulo, su UI, montaje, configuración de ejemplo, OpenAPI, pruebas y documentación. Esta corrección añade `infrastructure/proteccion.py` y `test_chatbot_protecciones.py` y modifica únicamente el módulo, pruebas y SDD.

Con autorización posterior, preservar primero el respaldo y los cambios ordinarios de `sprint3/despliegue`; preparar un parche que incluya solo el inventario del chatbot y reconciliar OpenAPI sobre la versión definitiva. Inspeccionar el diff de cada archivo y probar el arranque con la bandera desactivada antes de aprobar integración. No incorporar archivos privados ni el lanzador temporal local.

### B1 · Ocasiones de reserva

La equivalencia de las tres claves con el esquema público se comprueba mediante prueba. La UI sugiere Mesa íntima para 1–2, Familiar para 3–5 y Reunión desde 6 personas. La sugerencia del formulario y las reglas de asignación existentes se conservan.

### Escenario futuro k6 (sin ejecutar)

Sobre entorno completamente aislado y con Groq simulado, medir una línea base de pagos, pedidos y reservas con datos sintéticos y la misma configuración de Gunicorn. Después usar etapas 0, 200, 500, 1 000 y 2 000 usuarios virtuales concurrentes con mesetas de dos minutos y cinco minutos a 2 000, combinando consultas del chatbot y tráfico transaccional independiente. Inyectar latencia, timeouts y 5xx del proveedor simulado durante la meseta, y restablecerlo. Medir p95/p99, errores por ruta, cupos activos, reapertura y recuperación del circuito, hilos, Redis y RDS. Esperar 429 controlados en chatbot y ninguna pérdida de sesiones ni de consistencia transaccional. Definir antes del ensayo un presupuesto de deterioro transaccional frente a la línea base y detener la prueba si se supera. La prueba y cualquier cambio de Gunicorn o ECS requieren la autorización correspondiente.

#### Rutas exclusivas del worktree al finalizar

Los 68 archivos del entorno habitual se verificaron por SHA-256. En las rutas compartidas, la única diferencia es el OpenAPI versionado. Las rutas exclusivas son:

- `.kiro/specs/chatbot/design.md` (nuevo)
- `.kiro/specs/chatbot/presentacion.md` (nuevo)
- `.kiro/specs/chatbot/requirements.md` (nuevo)
- `.kiro/specs/chatbot/tasks.md` (nuevo)
- `backend/.env.example`
- `backend/app/__init__.py`
- `backend/app/modules/chatbot/__init__.py` (nuevo)
- `backend/app/modules/chatbot/application/__init__.py` (nuevo)
- `backend/app/modules/chatbot/application/ports.py` (nuevo)
- `backend/app/modules/chatbot/application/service.py` (nuevo)
- `backend/app/modules/chatbot/bootstrap.py` (nuevo)
- `backend/app/modules/chatbot/domain/__init__.py` (nuevo)
- `backend/app/modules/chatbot/domain/reglas.py` (nuevo)
- `backend/app/modules/chatbot/infrastructure/__init__.py` (nuevo)
- `backend/app/modules/chatbot/infrastructure/catalogo.py` (nuevo)
- `backend/app/modules/chatbot/infrastructure/contexto.py` (nuevo)
- `backend/app/modules/chatbot/infrastructure/groq.py` (nuevo)
- `backend/app/modules/chatbot/infrastructure/proteccion.py` (nuevo)
- `backend/app/modules/chatbot/presentation/__init__.py` (nuevo)
- `backend/app/modules/chatbot/presentation/routes.py` (nuevo)
- `backend/app/modules/chatbot/presentation/schemas.py` (nuevo)
- `backend/config.py`
- `backend/docs/openapi/chatbot/conversacion.yml` (nuevo)
- `backend/docs/openapi/chatbot/estado.yml` (nuevo)
- `backend/tests/integration/test_chatbot_fuentes_publicas.py` (nuevo)
- `backend/tests/integration/test_chatbot_routes.py` (nuevo)
- `backend/tests/unit/test_chatbot.py` (nuevo)
- `backend/tests/unit/test_chatbot_protecciones.py` (nuevo)
- `docs/chatbot.md` (nuevo)
- `frontend/src/App.jsx`
- `frontend/src/components/chatbot/AsistenteRaiz.jsx` (nuevo)
- `frontend/src/components/chatbot/asistente-raiz.css` (nuevo)
- `frontend/src/components/chatbot/montanas-andinas.svg` (nuevo)
- `frontend/src/components/chatbot/robot-chef.svg` (nuevo)
- `frontend/src/components/chatbot/tejido-andino.svg` (nuevo)
- `frontend/tests/asistenteRaiz.test.jsx` (nuevo)

## Cierre y preparación k6

La carga se separa en rendimiento, saturación, continuidad, fallo del proveedor y réplicas. Se diferencian abuso de una IP y demanda distribuida. La URL del simulador y la identidad de red se configuran solo en el lanzador de pruebas.

Los formatos de fecha válidos se normalizan a ISO antes de llamar al proveedor. El filtro reconoce expresiones de identidad o domicilio declarados y mantiene las preguntas sobre direcciones públicas. La detección depende de patrones lingüísticos y puede omitir datos implícitos o ambiguos. Los hechos utilizados en una respuesta de respaldo se verifican y se renderizan desde las herramientas públicas autorizadas.

El circuito conserva su pausa ante fallos reales del proveedor. Si una sonda agota el presupuesto antes de enviar una petición, se libera sin extender esa pausa. En Redis, cada origen puede consumir hasta un cuarto del límite diario global. El límite se aplica de manera atómica y por separado a los turnos y las llamadas al proveedor, junto con las cuotas existentes. Los visitantes que compartan una IP usan el mismo presupuesto por origen.

El [laboratorio](../../../backend/tests/carga_chatbot/README.md) ejecuta el adaptador HTTP con un simulador local y una clave ficticia. Los perfiles aíslan rendimiento, saturación, continuidad transaccional, fallo del proveedor y réplicas. El criterio relativo de p95 de la transacción se compara con una corrida de referencia; el resto de umbrales se configura en el archivo de k6. La capacidad de ECS requiere medición propia.

### Alcance de la medición Windows

Los resultados de k6 usan HTTP/1.0 del WSGI de laboratorio, dos procesos Flask, SQLite independiente y Redis no persistente. El límite de puertos de conexión de Windows detuvo la progresión a 500 VU. Las métricas de latencia y recursos describen esta combinación. Validar capacidad y conectividad con una plataforma representativa antes de extrapolar a producción.

### Admisión por origen

En `SesionesChat` cada operación incrementa atómicamente en Redis los contadores que le corresponden. Los turnos y las llamadas al proveedor mantienen ventanas separadas. Cada origen usa hasta la mitad de la cuota por minuto y un cuarto de la diaria, redondeados hacia abajo y con mínimo 1. Para los turnos se mantiene también el máximo de dos veces la cuota por conversación por origen. Con la configuración por defecto, el techo por origen es de 6 por minuto y 75 por día, sin modificar los máximos globales 12 y 300. Los orígenes compartidos, como NAT, comparten cuota. La redacción sigue degradando a hechos verificados al consumir la cuota restante.

## Recomendaciones por presupuesto y preferencias

Groq interpreta criterios y puede priorizar opciones verificadas. El dominio construye y valora combinaciones a partir de productos vigentes. Aplicación valida categorías y conserva contexto relevante. El widget reutiliza las tarjetas y muestra cada opción por separado. Las protecciones vigentes conservan sus límites.

## Activación de ECS mediante CI/CD

El plan compara la configuración web vigente con la deseada tras aprobar el CI. Un cambio exclusivo de activación reutiliza el digest y limita el change set de CloudFormation a Web.TaskDefinition. El parámetro Groq se referencia como secreto de ECS. El modelo y los límites conservan su configuración. El pipeline comprueba réplicas, destinos y el GET público de estado antes de aceptar la actualización. Las futuras publicaciones del backend mantienen la activación.
