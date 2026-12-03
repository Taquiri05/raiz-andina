/** Helpers compartidos por los specs E2E. Sin data-testid en la app todavía,
 * así que las acciones se ubican por placeholder/rol accesible — son los
 * mismos textos que un usuario real ve en pantalla. */

import { test } from "@playwright/test";

/** Backend real (Flask), no el dev server de Vite — para llamadas directas
 * a la API desde los specs (crear pedidos de prueba, forzar su pago). */
export const BACKEND_URL = "http://localhost:5000/api";

/** Public Key de PRUEBA (sandbox) de Mercado Pago (Paso 11). Ya no vive en el repositorio: se lee de la variable de
 * entorno MP_PUBLIC_KEY_TEST, definida en frontend/.env.local (ignorado por git; plantilla en frontend/.env.example)
 * o en el entorno del proceso (en CI sale del secreto MP_PUBLIC_KEY). Debe ser la misma app que MP_ACCESS_TOKEN en
 * backend/.env y VITE_MP_PUBLIC_KEY en frontend/.env (app tipo "Payments" clásica). Si falta, los specs @mp se omiten
 * con el aviso MOTIVO_SIN_CLAVE_MP; el resto de la suite no la necesita. */
export const MP_PUBLIC_KEY_TEST = (process.env.MP_PUBLIC_KEY_TEST || "").trim();
export const MOTIVO_SIN_CLAVE_MP = "falta MP_PUBLIC_KEY_TEST; defínela en frontend/.env.local";

/** Subida de fotos de producto (Cloudinary). Las credenciales las usa el backend (en local, desde backend/.env), que
 * Playwright no lee: fuera de CI se dan por disponibles y el spec corre como siempre. En CI solo si las tres variables
 * están en el entorno del proceso. Solo se comprueba que existan; sus valores nunca se imprimen. */
export const CLOUDINARY_DISPONIBLE =
  !process.env.CI ||
  ["CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET"].every((nombre) =>
    Boolean((process.env[nombre] || "").trim()),
  );
export const MOTIVO_SIN_CLOUDINARY = "Se omite: faltan credenciales de Cloudinary; corre en local";

/**
 * Tokeniza una tarjeta de prueba oficial de Mercado Pago Perú directamente
 * contra su API real (POST /v1/card_tokens) — no mockeado. Lo único que no
 * se ejercita por UI es el Card Payment Brick: su iframe de Secure Fields no
 * llega a inicializar bajo el Chromium que lanza Playwright (confirmado
 * también en el build de producción y sin relación con nuestro código — ver
 * el resumen del Paso 11), así que estos specs arman el mismo `token_pago`
 * que el Brick le pasaría a `PagoPedidoPage.handleSubmitTarjeta` y lo
 * mandan directo a `POST /pedidos/:id/pagos`, exactamente como lo haría el
 * navegador. `cardholderName` controla el resultado en sandbox: "APRO"
 * aprueba, "FUND" rechaza por fondos insuficientes.
 */
export async function tokenizarTarjetaMercadoPago(request, cardholderName) {
  const respuesta = await request.post(
    `https://api.mercadopago.com/v1/card_tokens?public_key=${MP_PUBLIC_KEY_TEST}`,
    {
      data: {
        card_number: "4009175332806176",
        security_code: "123",
        expiration_month: 11,
        expiration_year: 2030,
        cardholder: { name: cardholderName, identification: { type: "DNI", number: "12345678" } },
      },
    }
  );
  if (!respuesta.ok()) {
    throw new Error(`No se pudo tokenizar la tarjeta de prueba: ${respuesta.status()} ${await respuesta.text()}`);
  }
  const datos = await respuesta.json();
  return datos.id;
}

/** POST /api/pedidos/:id/pagos con un token de tarjeta ya generado. */
export async function pagarConTarjeta(request, pedidoId, { token, monto, tokenSeguimiento }) {
  const respuesta = await request.post(`${BACKEND_URL}/pedidos/${pedidoId}/pagos`, {
    data: {
      metodo: "TARJETA",
      monto,
      token_pago: { token, payment_method_id: "visa", installments: 1 },
    },
    headers: { "X-Seguimiento-Token": tokenSeguimiento },
  });
  if (!respuesta.ok()) {
    throw new Error(`No se pudo pagar el pedido ${pedidoId}: ${respuesta.status()} ${await respuesta.text()}`);
  }
  return respuesta.json();
}

/** POST /api/auth/login — usado para conseguir un access token de staff sin pasar por la UI. */
export async function loginPorApi(request, { email, password }) {
  const respuesta = await request.post(`${BACKEND_URL}/auth/login`, { data: { email, password } });
  if (!respuesta.ok()) {
    throw new Error(`No se pudo iniciar sesión como ${email}: ${respuesta.status()}`);
  }
  const datos = await respuesta.json();
  return datos.access_token;
}

/** PATCH /api/pedidos/:id/estado — avanza el estado de cocina (RF-PED-04), requiere staff. */
export async function avanzarEstadoPedido(request, token, pedidoId, estado) {
  const respuesta = await request.patch(`${BACKEND_URL}/pedidos/${pedidoId}/estado`, {
    headers: { Authorization: `Bearer ${token}` },
    data: { estado },
  });
  if (!respuesta.ok()) {
    throw new Error(`No se pudo avanzar el pedido ${pedidoId} a ${estado}: ${respuesta.status()}`);
  }
  return respuesta.json();
}

/** Email único por corrida, para poder repetir el registro sin chocar con uno previo. */
export function emailUnico(prefijo = "e2e") {
  return `${prefijo}.${Date.now()}.${Math.floor(Math.random() * 100000)}@raizandina.pe`;
}

/**
 * Crea un pedido de invitado para `sedeId` directamente por API (RF-PED-01
 * a 03), sin pasar por la UI de carrito/checkout — el Paso 12 (KDS) no
 * necesita ejercitar ese flujo de nuevo, solo partir de un pedido real.
 * Devuelve el pedido creado (incluye `id`, `codigo`, `estado_pago`).
 */
export async function crearPedidoDeSede(request, sedeId, { nombreProducto = "Puca Picante", cantidad = 1 } = {}) {
  const respuestaPlatillos = await request.get(`${BACKEND_URL}/platillos?sede_id=${sedeId}`);
  const platillos = await respuestaPlatillos.json();
  const producto = platillos.find((p) => p.nombre === nombreProducto);
  if (!producto) {
    throw new Error(`No se encontró "${nombreProducto}" en la sede ${sedeId} (¿corriste seed.py?).`);
  }

  const respuesta = await request.post(`${BACKEND_URL}/pedidos`, {
    data: {
      sede_id: sedeId,
      modalidad: "RECOJO",
      items: [{ producto_id: producto.id, cantidad }],
      invitado_nombre: "KDS E2E",
      invitado_telefono: "987000111",
      invitado_email: emailUnico("kds"),
    },
  });
  if (!respuesta.ok()) {
    throw new Error(`No se pudo crear el pedido de prueba: ${respuesta.status()} ${await respuesta.text()}`);
  }
  return respuesta.json();
}

/**
 * Fuerza `estado_pago=CONFIRMADO` en un pedido sin pasar por Culqi (todavía
 * no hay cuenta real, ver backend/app/integrations/culqi.py) — solo
 * disponible fuera de "production" (backend/app/routes/dev_routes.py).
 * Replica los mismos eventos de Socket.IO que dispararía un webhook real,
 * así que sirve para probar el tablero de cocina en tiempo real (Paso 12).
 */
export async function forzarPagoConfirmado(request, pedidoId) {
  const respuesta = await request.post(`${BACKEND_URL}/dev/pedidos/${pedidoId}/confirmar-pago`);
  if (!respuesta.ok()) {
    throw new Error(`No se pudo forzar el pago del pedido ${pedidoId}: ${respuesta.status()}`);
  }
  return respuesta.json();
}

/**
 * Deja un pedido pagado y "envejecido" (solo desarrollo): retrocede su reloj
 * de espera `minutos` para que la tarea de alerta lo considere demorado.
 */
export async function crearPedidoPagadoEnvejecido(request, sedeId, minutos = 30) {
  const pedido = await crearPedidoDeSede(request, sedeId);
  await forzarPagoConfirmado(request, pedido.id);
  const respuesta = await request.post(`${BACKEND_URL}/dev/pedidos/${pedido.id}/envejecer`, {
    data: { minutos },
  });
  if (!respuesta.ok()) throw new Error(`No se pudo envejecer el pedido ${pedido.id}: ${respuesta.status()}`);
  return pedido;
}

/** Corre una vez la tarea periódica de alerta de demora (solo desarrollo). */
export async function ejecutarAlertaDemora(request) {
  const respuesta = await request.post(`${BACKEND_URL}/dev/alertas-demora/ejecutar`);
  if (!respuesta.ok()) throw new Error(`No se pudo ejecutar la alerta de demora: ${respuesta.status()}`);
  return (await respuesta.json()).emitidas;
}

/** Registra un cliente por API y devuelve sus credenciales y su token. */
export async function registrarClienteApi(request, prefijo = "cliente") {
  const email = emailUnico(prefijo);
  const password = "Cliente12345!";
  const alta = await request.post(`${BACKEND_URL}/auth/registro`, {
    data: { nombre: "Cliente E2E", email, password, telefono: "987654321" },
  });
  if (!alta.ok()) throw new Error(`No se pudo registrar al cliente: ${alta.status()} ${await alta.text()}`);
  const token = await loginPorApi(request, { email, password });
  return { email, password, token };
}

/** Crea y entrega un pedido pagado de un cliente por API para que acumule puntos. */
export async function entregarPedidoDeCliente(request, token, { cantidad = 2, extra = {} } = {}) {
  const platillos = await (await request.get(`${BACKEND_URL}/platillos?sede_id=1`)).json();
  const producto = platillos.find((p) => p.nombre === "Puca Picante");
  const crear = await request.post(`${BACKEND_URL}/pedidos`, {
    headers: { Authorization: `Bearer ${token}` },
    data: { sede_id: 1, modalidad: "RECOJO", items: [{ producto_id: producto.id, cantidad }], ...extra },
  });
  if (!crear.ok()) throw new Error(`No se pudo crear el pedido del cliente: ${crear.status()} ${await crear.text()}`);
  const pedido = await crear.json();
  await forzarPagoConfirmado(request, pedido.id);
  const cocina = await loginPorApi(request, { email: "cocina.sede1@raizandina.pe", password: "Cocina123!" });
  const admin = await loginPorApi(request, { email: "admin.sede1@raizandina.pe", password: "AdminSede123!" });
  await avanzarEstadoPedido(request, cocina, pedido.id, "EN_PREPARACION");
  await avanzarEstadoPedido(request, cocina, pedido.id, "LISTO");
  await avanzarEstadoPedido(request, admin, pedido.id, "ENTREGADO");
  return pedido;
}

/**
 * Cliente con puntos y un cupón ya canjeado, para pruebas de interfaz de
 * Fidelización. Devuelve el cliente, el código del cupón y el id del catálogo
 * (hay que desactivarlo al terminar).
 */
export async function prepararClienteConCupon(request) {
  const cabecera = await cabeceraSuperAdmin(request);
  const catalogo = await request.post(`${BACKEND_URL}/admin/fidelizacion/catalogo`, {
    headers: cabecera,
    data: { nombre: `Cupón UI ${Date.now()}`, puntos_requeridos: 10, tipo_descuento: "MONTO", valor: 5, vigencia_dias: 30 },
  });
  const catalogoId = (await catalogo.json()).id;
  const cliente = await registrarClienteApi(request, "ui");
  await entregarPedidoDeCliente(request, cliente.token, { cantidad: 2 });
  const canje = await request.post(`${BACKEND_URL}/fidelizacion/canjes`, {
    headers: { Authorization: `Bearer ${cliente.token}` },
    data: { catalogo_id: catalogoId },
  });
  return { cliente, catalogoId, codigo: (await canje.json()).cupon.codigo };
}

/** Desactiva un cupón del catálogo creado por una prueba. */
export async function apagarCuponDeCatalogo(request, catalogoId) {
  await request.patch(`${BACKEND_URL}/admin/fidelizacion/catalogo/${catalogoId}/estado`, {
    headers: await cabeceraSuperAdmin(request),
    data: { activo: false },
  });
}

/** Cabeceras de la cuenta SUPER_ADMIN semilla, para preparar el programa de fidelización. */
export async function cabeceraSuperAdmin(request) {
  const token = await loginPorApi(request, { email: "superadmin@raizandina.pe", password: "SuperAdmin123!" });
  return { Authorization: `Bearer ${token}` };
}

/**
 * Deja el salón de una sede sin cuentas abiertas ni mesas ocupadas de pruebas
 * anteriores (los specs comparten MySQL). Usa solo la API pública de los roles
 * reales: el mozo cancela/entrega/cobra y cocina avanza lo que ya salió a cocina.
 */
export async function limpiarSalon(request, mozo, cocina) {
  const tokenMozo = await loginPorApi(request, mozo);
  const tokenCocina = await loginPorApi(request, cocina);
  const cab = (t) => ({ Authorization: `Bearer ${t}` });
  const cuentas = await (await request.get(`${BACKEND_URL}/cuentas?estado=ABIERTA`, { headers: cab(tokenMozo) })).json();
  for (const cuenta of cuentas) {
    for (const pedido of cuenta.pedidos || []) {
      if (pedido.estado === "RECIBIDO") {
        await request.post(`${BACKEND_URL}/pedidos/${pedido.id}/cancelar`, { headers: cab(tokenMozo) });
      } else if (pedido.estado === "EN_PREPARACION" || pedido.estado === "LISTO") {
        if (pedido.estado === "EN_PREPARACION") await avanzarEstadoPedido(request, tokenCocina, pedido.id, "LISTO");
        await avanzarEstadoPedido(request, tokenMozo, pedido.id, "ENTREGADO");
      }
    }
    await request.post(`${BACKEND_URL}/cuentas/${cuenta.id}/cierre`, { headers: cab(tokenMozo), data: { metodo: "EFECTIVO" } });
  }
  const mesas = await (await request.get(`${BACKEND_URL}/mesas/salon`, { headers: cab(tokenMozo) })).json();
  for (const mesa of mesas.filter((m) => m.estado === "OCUPADA" && !m.cuenta)) {
    await request.post(`${BACKEND_URL}/mesas/${mesa.id}/liberar`, { headers: cab(tokenMozo) });
  }
}

/**
 * Desactiva por API (SUPER_ADMIN) la sede con ese nombre exacto; si no existe o ya está
 * desactivada no hace nada. Lanza si la desactivación falla.
 */
export async function desactivarSedePorNombre(request, nombre) {
  const cabecera = await cabeceraSuperAdmin(request);
  const sedes = await (await request.get(`${BACKEND_URL}/sedes/admin`, { headers: cabecera })).json();
  const sede = sedes.find((s) => s.nombre === nombre);
  if (!sede || !sede.activa) return;
  const r = await request.patch(`${BACKEND_URL}/sedes/${sede.id}/estado`, { headers: cabecera, data: { activa: false } });
  if (!r.ok()) throw new Error(`No se pudo desactivar la sede "${nombre}": ${r.status()}`);
}

/**
 * Ejecuta `cuerpo` y, pase lo que pase, deja desactivada la sede `nombre` que la prueba creó.
 * Si la limpieza falla, el fallo se ve (consola y anotación de la prueba) y, cuando la prueba
 * había pasado, la hace fallar; si la prueba ya había fallado, se conserva su error original.
 */
export async function conSedeDesactivadaAlFinal(request, nombre, cuerpo) {
  let errorPrueba = null;
  try {
    await cuerpo();
  } catch (error) {
    errorPrueba = error;
    throw error;
  } finally {
    try {
      await desactivarSedePorNombre(request, nombre);
    } catch (errorLimpieza) {
      console.error(`[limpieza] ${errorLimpieza.message}`);
      test.info().annotations.push({ type: "limpieza-fallida", description: errorLimpieza.message });
      if (!errorPrueba) throw errorLimpieza;
    }
  }
}

/** Llena y envía el formulario de /login. No espera la redirección resultante. */
export async function login(page, { email, password }) {
  await page.goto("/login");
  await page.getByPlaceholder("tucorreo@ejemplo.com").fill(email);
  await page.getByPlaceholder("••••••••").fill(password);
  await page.getByRole("button", { name: "Ingresar" }).click();
}

/** Llena y envía el formulario de /registro. No espera la redirección resultante. */
export async function registrar(page, { nombre, email, password, telefono }) {
  await page.goto("/registro");
  await page.getByPlaceholder("Juan Pérez").fill(nombre);
  await page.getByPlaceholder("tucorreo@ejemplo.com").fill(email);
  if (telefono) {
    await page.getByPlaceholder("987 654 321").fill(telefono);
  }
  await page.getByPlaceholder("Mínimo 8 caracteres").fill(password);
  await page.getByRole("button", { name: "Crear cuenta" }).click();
}

/**
 * Va a /elegir-sede y hace clic en la primera sede de la lista (guardándola
 * en el sedeStore, RF-MEN-00). Retorna su nombre. No espera la redirección
 * a "/" resultante.
 */
export async function elegirPrimeraSede(page) {
  await page.goto("/elegir-sede");
  const primeraSede = page.getByRole("heading", { level: 3 }).first();
  await primeraSede.waitFor();
  const nombreSede = (await primeraSede.textContent()).trim();
  await primeraSede.click();
  return nombreSede;
}

/**
 * Agrega un producto disponible al carritoStore (Paso 10) desde la carta ya
 * cargada en pantalla. "Puca Picante" está sembrado y disponible en las 3
 * sedes (backend/seed.py), así que sirve como valor por defecto estable.
 */
export async function agregarProductoDisponible(page, nombre = "Puca Picante") {
  const tarjeta = page.locator('[data-disponible="true"]', { hasText: nombre });
  await tarjeta.getByRole("button", { name: /Agregar al carrito/ }).click();
}

/**
 * Llena el formulario de /carrito como invitado (sin sesión) y confirma.
 * Los radios de modalidad están visualmente ocultos (sr-only) dentro de un
 * <label>; se clickea el texto del label en vez del input para que
 * funcione igual con o sin CSS aplicado.
 */
export async function completarCheckoutInvitado(
  page,
  { nombre, telefono, email, modalidad = "RECOJO", direccion }
) {
  await page.getByPlaceholder("Juan Pérez").fill(nombre);
  await page.getByPlaceholder("987 654 321").fill(telefono);
  await page.getByPlaceholder("tucorreo@ejemplo.com").fill(email);
  if (modalidad === "DELIVERY") {
    await page.getByText("Delivery a domicilio").click();
    if (direccion) {
      await page.getByPlaceholder("Av. Ejemplo 123, referencia").fill(direccion);
    }
  }
  await page.getByRole("button", { name: "Continuar al pago" }).click();
}

/**
 * Crea una mesa familiar en la sede del administrador con un número libre.
 * El número se elige al azar entre 100 y 899; como la base de desarrollo acumula mesas de
 * corridas anteriores, un choque (409) se reintenta con otro número en vez de fallar la prueba.
 */
export async function crearMesaDeReserva(request, adminSede, { capacidad = 4 } = {}) {
  const token = await loginPorApi(request, adminSede);
  let ultima = "";
  for (let intento = 0; intento < 15; intento += 1) {
    const numero = 100 + Math.floor(Math.random() * 800);
    const respuesta = await request.post(`${BACKEND_URL}/mesas`, {
      headers: { Authorization: `Bearer ${token}` },
      data: { numero, capacidad, tipo_ocasion: "familiar" },
    });
    if (respuesta.ok()) return numero;
    ultima = `${respuesta.status()} ${await respuesta.text()}`;
    if (respuesta.status() !== 409) break;
  }
  throw new Error(`No se pudo crear la mesa E2E: ${ultima}`);
}
