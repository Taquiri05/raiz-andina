"""Fachada compatible para el módulo Pedidos.

Los casos de uso, persistencia y lógica de seguimiento se migraron a
``app.modules.pedidos``. Se conserva esta superficie temporal para rutas,
Socket.IO y pruebas que aún importan el nombre histórico ``takeaway``.
"""
from app.modules.pedidos.bootstrap import crear_servicio_pedidos


def _servicio():
    return crear_servicio_pedidos()


def calcular_total_pedido(items): return _servicio().calcular_total_pedido(items)
def crear_pedido_takeaway(datos): return _servicio().crear_pedido_takeaway(datos)
def consultar_estado_por_codigo(codigo, **credenciales): return _servicio().consultar_estado_por_codigo(codigo, **credenciales)
def listar_pedidos(fecha=None, estado=None, sede_id=None): return _servicio().listar_pedidos(fecha, estado, sede_id)
def obtener_pedido(pedido_id, sede_id=None): return _servicio().obtener_pedido(pedido_id, sede_id)
def actualizar_estado_pedido(pedido_id, nuevo_estado, sede_id=None, actor_id=None): return _servicio().actualizar_estado_pedido(pedido_id, nuevo_estado, sede_id, actor_id)
def calcular_tiempo_estimado_min(sede_id, modalidad): return _servicio().calcular_tiempo_estimado_min(sede_id, modalidad)
def listar_pedidos_cocina(sede_id=None): return _servicio().listar_pedidos_cocina(sede_id)
def crear_pedido(datos, usuario_id=None): return _servicio().crear_pedido(datos, usuario_id)
def consultar_pedido_por_codigo(codigo, **credenciales): return _servicio().consultar_pedido_por_codigo(codigo, **credenciales)
def listar_pedidos_cliente(usuario_id, pagina=1, por_pagina=10): return _servicio().listar_pedidos_cliente(usuario_id, pagina, por_pagina)
def cambiar_estado_pedido(pedido_id, nuevo_estado, sede_id=None, usuario_id=None, rol=None): return _servicio().cambiar_estado_pedido(pedido_id, nuevo_estado, sede_id, usuario_id, rol)
def listar_pedidos_admin(estado=None, estado_pago=None, fecha_desde=None, fecha_hasta=None, sede_id=None, paginacion=None): return _servicio().listar_pedidos_admin(estado, estado_pago, fecha_desde, fecha_hasta, sede_id, paginacion)
def obtener_pedido_admin(pedido_id, sede_id=None): return _servicio().obtener_pedido_admin(pedido_id, sede_id)


def _datos_evento_pedido(pedido, **datos_adicionales):
    return _servicio()._datos_evento_pedido(pedido, **datos_adicionales)


def _pedido_a_dict_kds(pedido):
    return _servicio()._pedido_a_dict_kds(pedido)
