# Límite de conexiones del laboratorio Windows

A 500 VU, k6 registró 2.948 errores inesperados en turnos del chatbot. El registro original contiene `connectex: Only one usage of each socket address (protocol/network address/port) is normally permitted` al conectar por loopback con 6501 y 6502. La salida de k6 fue 99 por incumplir `chat_errores_inesperados`. Los errores de conexión no se contaron como rechazos HTTP 429.

Después de la corrida, `netsh int ipv4 show dynamicport tcp` mostró inicio 49152 y 16.384 puertos. Una muestra de `Get-NetTCPConnection -State TimeWait` filtrada a loopback y puertos del laboratorio observó 12.543 conexiones. La acumulación es coherente con presión sobre los puertos efímeros del generador local, que usa el servidor WSGI HTTP/1.0 de este laboratorio. El muestreo posterior no captura el estado exacto en el instante de cada error. En la corrida fallida el pico de CPU del equipo fue 39 %, la memoria disponible mínima 2.679 MiB y Redis registró cero rechazos de conexión.

Se detuvo la progresión. Los valores siguientes (1.000 y 2.000 VU) quedaron sin ejecutar. La configuración de red de Windows permaneció intacta. [Registro original de 500 VU](nivel-distribuida-500/k6.err)
