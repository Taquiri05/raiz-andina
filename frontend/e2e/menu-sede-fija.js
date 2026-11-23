// =============================================================================
// e2e/menu-sede-fija.js
// Escenario compartido de los E2E del menú (Paso 26, D9): una sede FIJA («E2E Sede Menu (no usar)», se crea una sola vez,
// se reactiva al empezar y se deja DESACTIVADA al terminar), productos propios, un cliente fijo con UN pedido ENTREGADO
// que se REUTILIZA (solo se crea y se lleva hasta ENTREGADO si todavía no existe). No acumula pedidos.
// =============================================================================
import { expect } from "@playwright/test";
import { BACKEND_URL, cabeceraSuperAdmin, forzarPagoConfirmado } from "./helpers";

export const NOMBRE_SEDE = "E2E Sede Menu (no usar)";
export const PRODUCTO_COMPRADO = "Plato Menu E2E A";
export const PRODUCTO_NO_COMPRADO = "Plato Menu E2E B";
export const CLIENTE = { email: "menu.e2e@example.com", password: "MenuE2e12345!", nombre: "Cliente Menu E2E" };

export const estado = { sedeId: null, productos: {}, cliente: null, tokenCliente: null };

export async function prepararEscenario(request, extras = []) {
  const cab = await cabeceraSuperAdmin(request);
  const sedes = await (await request.get(`${BACKEND_URL}/sedes/admin`, { headers: cab })).json();
  let sede = sedes.find((s) => s.nombre === NOMBRE_SEDE);
  if (!sede) {
    const alta = await request.post(`${BACKEND_URL}/sedes`, {
      headers: cab,
      data: { nombre: NOMBRE_SEDE, direccion: "Jr. Menu 1, Ayacucho", hora_apertura: "00:00", hora_cierre: "23:59" },
    });
    if (!alta.ok()) throw new Error(`No se pudo crear la sede de prueba: ${alta.status()} ${await alta.text()}`);
    sede = await alta.json();
  }
  estado.sedeId = sede.id;
  const activar = await request.patch(`${BACKEND_URL}/sedes/${sede.id}/estado`, { headers: cab, data: { activa: true } });
  if (!activar.ok()) throw new Error(`No se pudo activar la sede de prueba: ${activar.status()}`);

  const categorias = await (await request.get(`${BACKEND_URL}/categorias?sede_id=${sede.id}`)).json();
  const existentes = [
    ...(await (await request.get(`${BACKEND_URL}/platillos?sede_id=${sede.id}&activo=true`)).json()),
    ...(await (await request.get(`${BACKEND_URL}/platillos?sede_id=${sede.id}&activo=false`)).json()),
  ];
  const requeridos = [{ nombre: PRODUCTO_COMPRADO, precio: 10, categoria: 0 }, { nombre: PRODUCTO_NO_COMPRADO, precio: 10, categoria: 0 }, ...extras];
  for (const { nombre, precio, categoria, etiquetas } of requeridos) {
    let producto = existentes.find((p) => p.nombre === nombre);
    if (!producto) {
      const alta = await request.post(`${BACKEND_URL}/platillos`, {
        headers: cab,
        data: { nombre, descripcion: "Plato de prueba", precio, categoria_id: (categorias[categoria] || categorias[0]).id, sede_id: sede.id },
      });
      if (!alta.ok()) throw new Error(`No se pudo crear ${nombre}: ${alta.status()} ${await alta.text()}`);
      producto = await alta.json();
    } else if (!producto.activo) {
      await request.patch(`${BACKEND_URL}/platillos/${producto.id}/estado`, { headers: cab, data: { activo: true } });
    }
    estado.productos[nombre] = producto.id;
    if (etiquetas) {
      await request.put(`${BACKEND_URL}/platillos/${producto.id}/etiquetas`, { headers: cab, data: { etiquetas } });
    }
  }

  // Cliente fijo: se registra solo la primera vez.
  let intento = await request.post(`${BACKEND_URL}/auth/login`, { data: { email: CLIENTE.email, password: CLIENTE.password } });
  if (!intento.ok()) {
    const alta = await request.post(`${BACKEND_URL}/auth/registro`, {
      data: { nombre: CLIENTE.nombre, email: CLIENTE.email, password: CLIENTE.password, telefono: "987654321" },
    });
    if (!alta.ok()) throw new Error(`No se pudo registrar al cliente fijo: ${alta.status()} ${await alta.text()}`);
    intento = await request.post(`${BACKEND_URL}/auth/login`, { data: { email: CLIENTE.email, password: CLIENTE.password } });
  }
  estado.tokenCliente = (await intento.json()).access_token;
  const auth = { Authorization: `Bearer ${estado.tokenCliente}` };

  // ¿Ya tiene un pedido ENTREGADO en la sede fija? Se reutiliza; solo si no, se crea y se lleva hasta ENTREGADO.
  const historial = await (await request.get(`${BACKEND_URL}/pedidos/mis-pedidos?por_pagina=50`, { headers: auth })).json();
  const entregado = (historial.pedidos || []).find((p) => p.sede_id === sede.id && p.estado === "ENTREGADO");
  if (!entregado) {
    const crear = await request.post(`${BACKEND_URL}/pedidos`, {
      headers: auth,
      data: { sede_id: sede.id, modalidad: "RECOJO", items: [{ producto_id: estado.productos[PRODUCTO_COMPRADO], cantidad: 1 }] },
    });
    if (!crear.ok()) throw new Error(`No se pudo crear el pedido del cliente fijo: ${crear.status()} ${await crear.text()}`);
    const pedido = await crear.json();
    try {
      await forzarPagoConfirmado(request, pedido.id);
      for (const siguiente of ["EN_PREPARACION", "LISTO", "ENTREGADO"]) {
        const r = await request.patch(`${BACKEND_URL}/pedidos/${pedido.id}/estado`, { headers: cab, data: { estado: siguiente } });
        if (!r.ok()) throw new Error(`No se pudo pasar el pedido a ${siguiente}: ${r.status()}`);
      }
    } catch (error) {
      // No dejar un pedido a medias en la base compartida.
      await request.patch(`${BACKEND_URL}/pedidos/${pedido.id}/estado`, { headers: cab, data: { estado: "CANCELADO" } });
      throw error;
    }
  }
}

export async function limpiarFavoritos(request) {
  if (!estado.tokenCliente) return;
  for (const id of Object.values(estado.productos)) {
    await request.delete(`${BACKEND_URL}/favoritos/${id}`, { headers: { Authorization: `Bearer ${estado.tokenCliente}` } });
  }
}

export async function abrirCartaDeLaSedeDePrueba(page) {
  await page.goto("/elegir-sede");
  await page.getByRole("heading", { name: NOMBRE_SEDE }).click();
  await expect(page).toHaveURL("/");
}


export { estado as escenario };
