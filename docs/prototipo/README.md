# Prototipo interactivo — Raíz Andina

Prototipo navegable de Raíz Andina, con datos de ejemplo, sin cobros reales y sin backend. Sirve como referencia visual del sistema.

| Dato | Valor |
|------|-------|
| **Enlace** | https://raiz-andina.jhonatan-conde-27.chatgpt.site/ |
| **Herramienta** | ChatGPT (prototipo web generado e interactivo) |
| **Fidelidad** | Alta, interactivo |
| **Roles** | 5: Cliente, Cocina, Administrador de sede, Mozo y Súper Administrador |
| **Autor** | Jhonatan Conde Taquiri (27221201) |
| **Capturas** | No se incluyen; el prototipo se revisa directamente en el enlace |

> **El prototipo es una simulación.** Los pagos (incluido PagoEfectivo), las reservas, los cobros presenciales y los accesos son simulados: no hay conexión con Mercado Pago, base de datos ni backend. Los datos son de ejemplo.

## Estado de validación

- **Aprobado por la docente (Ing. Richard Zapata).**
- El prototipo valida la interfaz y los flujos. En la codificación, el sistema real debe cumplir los criterios de calidad definidos en las especificaciones: rendimiento, escalabilidad, tiempo real, disponibilidad, seguridad, integridad, modificabilidad, usabilidad, observabilidad y portabilidad.
- La fuente de verdad del alcance son las especificaciones (`.kiro/specs/`).

## Roles y pantallas

### Cliente
Sedes, carta, carrito, checkout, pago (incluye PagoEfectivo), seguimiento, reservas, login, registro, recuperar contraseña, nueva clave, mi cuenta, favoritos, fidelización y comprobante.

### Cocina
Tablero KDS (muestra "Mesa N" para los pedidos de mesa).

### Administrador de sede
Productos, pedidos, inventario, reservas, pagos, alertas y mesas.

### Mozo
Mesas (Libre, Ocupada, Reservada), abrir cuenta, tomar pedido por rondas, enviar a cocina, entregar y cerrar cuenta con cobro presencial (Efectivo o Tarjeta).

### Súper Administrador
Resumen, sedes, cuentas (incluye crear Mozo), parámetros, auditoría y reportes.

## Cuentas de ejemplo

Las claves de desarrollo no se documentan aquí: ver `backend/seed.py` (cuentas semilla) y el código del prototipo.

| Rol | Correo |
|-----|--------|
| Cliente | valeria@example.com |
| Administrador de sede | lucia@raizandina.demo, daniel@raizandina.demo, ana@raizandina.demo |
| Cocina | cocina1@raizandina.demo a cocina3@raizandina.demo |
| Mozo | mozo1@raizandina.demo a mozo3@raizandina.demo |
| Súper Administrador | super@raizandina.demo |

## Cómo abrirlo

1. Abre https://raiz-andina.jhonatan-conde-27.chatgpt.site/ en el navegador (no requiere instalación).
2. Navega como visitante o inicia sesión con una de las cuentas de ejemplo (claves: ver backend/seed.py) para ver el panel de cada rol.
3. Para cambiar de rol, cierra sesión e ingresa con otra cuenta.
## Relación con el sistema real (corte 07/11/2026)

El prototipo muestra más de lo que hoy implementa el sistema. Pantallas del prototipo **sin equivalente real todavía**: reportes con gráficos del Súper Administrador, reembolsos y comprobantes desde pagos, lista de espera de reservas y recomendaciones, favoritos y calificaciones de la carta. El estado verificado de cada módulo está en `raiz-andina-estado-proyecto.md` y en `.kiro/specs/requirements.md` (§5.11).
