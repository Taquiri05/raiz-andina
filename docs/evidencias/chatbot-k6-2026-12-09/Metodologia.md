# Método y alcance de las mediciones

La ejecución utilizó el binario autónomo oficial de Grafana k6 v2.4.0 para Windows amd64. Se comprobó el SHA-256 del ZIP antes de extraerlo. La hoja de equipo registra CPU, RAM, versión de Python e identificador de la imagen local de Redis. [Publicación oficial de k6](https://github.com/grafana/k6/releases/tag/v2.4.0)

Cada corrida usó SQLite y Redis independientes, dos procesos Flask en loopback, un simulador HTTP de Groq y la pasarela de pagos de pruebas del proyecto. El arranque verifica que un intento de resolver un nombre externo sea bloqueado por el aislamiento. k6 usó destinos 127.0.0.1, sin redirecciones ni telemetría. No se usaron los servicios web habituales como destinos de carga.

Los niveles usaron 25 segundos por etapa. Los ensayos de continuidad usaron tres fases antes, durante y después de 25 segundos cada una, más un intervalo de 5 segundos antes de la fase posterior. El perfil normal y el de réplicas duraron dos minutos según el guion. Un VU representa un usuario programado por k6, con un máximo de cuatro turnos de chatbot procesados a la vez en las réplicas del laboratorio. El motor puede mostrar un VU adicional de monitoreo o controles auxiliares.

La tabla de resultados conserva RPS totales y las latencias p50, p95 y p99. El p95 admitido se calcula solo con HTTP 200 de turnos del chatbot, fuera de comprobaciones, y se muestra por separado del p95 de HTTP 429. Los códigos HTTP de la tabla general incluyen diagnósticos y comprobaciones. La latencia de SQLite mide tiempo acumulado de sentencias exitosas bajo el cursor, mientras que continuidad mide el tiempo HTTP completo. Los contadores de Redis y de concurrencia son muestras y el pico del simulador queda registrado dentro de ese proceso. CPU y memoria libre se midieron en el equipo. La métrica de memoria de los lanzadores Python corresponde al PID de arranque de Windows y puede excluir el intérprete hijo.

Los perfiles fallidos conservan su salida original. En el primer humo, la carta, la disponibilidad y la reserva sintética respondieron correctamente. El pedido devolvió HTTP 400 porque el guion incluía `sede_id`, campo ajeno al contrato de Takeaway. Se corrigió solo la solicitud del laboratorio y se guardó la repetición en `humo-2`.

Los resultados caracterizan este equipo, su red Windows, el servidor WSGI, SQLite y el simulador. El escalamiento de ECS, la capacidad de RDS, la latencia real de Groq y la capacidad sostenida de conversaciones simultáneas requieren mediciones distintas.
