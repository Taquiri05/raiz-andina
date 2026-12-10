"""Servicios de pedidos (RF-PED-01 a 07).

Nota histórica: este módulo nació como el flujo de "pedido para llevar" del
proyecto heredado (Leña y Carbón) — `crear_pedido_takeaway`,
`actualizar_estado_pedido`, etc. Ese flujo se mantiene intacto para no
romper las integraciones/pruebas que dependen de él (guest checkout simple,
sin sede real, cancelación solo desde RECIBIDO). El módulo Pedidos completo
del Paso 5 (sede, delivery/recojo, pago, tiempo estimado, historial de
estados, Socket.IO) se agrega como funciones nuevas en este mismo archivo,
sobre los mismos modelos `Pedido`/`DetallePedido`/`PedidoHistorialEstado`.
"""
from datetime import date, datetime
import hashlib
import hmac
import json

from sqlalchemy import and_, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import lazyload
from decimal import Decimal
from typing import Optional

from app.core.domain.paginacion import Paginacion, pagina_de
from app.core.events import publish
from app.extensions import db
from app.services.auditoria_service import registrar_auditoria
from app.models.detalle_pedido import DetallePedido
from app.models.fidelizacion import Cupon
from app.models.mesa import Mesa
from app.models.pago import Pago
from app.models.parametro import Parametro
from app.models.pedido import Pedido
from app.models.pedido_historial_estado import PedidoHistorialEstado
from app.models.producto import Producto
from app.models.usuario import Usuario
from app.modules.pedidos.domain.nombre_corto import nombre_corto_cliente
from app.modules.pedidos.infrastructure.cupones import crear_puerto_cupones
from app.utils.decorators import verificar_sede
from app.utils.exceptions import ServiceError
from app.core.domain.tiempo import ahora_columna

from app.modules.pedidos.domain.sede import SEDE_TAKEAWAY, exigir_sede_activa
from app.modules.pedidos.infrastructure.sedes import SedeDePedidosSql


def calcular_total_pedido(items: list[dict]) -> Decimal:
    """
    Calcula el total de un pedido a partir de ítems con precio unitario (RN-06).
    items: [{platillo_id, cantidad, precio_unitario?}]
    """
    total = Decimal("0.00")
    for item in items:
        cantidad = item["cantidad"]
        if "precio_unitario" in item:
            precio = Decimal(str(item["precio_unitario"]))
        else:
            platillo = db.session.get(Producto, item["platillo_id"])
            if not platillo:
                raise ServiceError(f"Platillo {item['platillo_id']} no encontrado.", 400)
            precio = Decimal(str(platillo.precio))
        total += precio * cantidad
    return total.quantize(Decimal("0.01"))


def _validar_items_disponibles(items: list[dict]) -> list[dict]:
    """Valida que todos los productos existan y estén activos."""
    items_validados = []
    for item in items:
        platillo = db.session.get(Producto, item["platillo_id"])
        if not platillo:
            raise ServiceError(
                f"Platillo con id {item['platillo_id']} no encontrado.",
                400,
                campo="platillo_id",
            )
        if not platillo.activo:
            raise ServiceError(
                f"El platillo '{platillo.nombre}' no está disponible.",
                422,
                campo="platillo_id",
            )
        items_validados.append({
            "platillo_id": platillo.id,
            "nombre_producto": platillo.nombre,
            "cantidad": item["cantidad"],
            "precio_unitario": platillo.precio,
        })
    return items_validados


def crear_pedido_takeaway(datos: dict, usuario_id: int | None = None,
                          intento: str | None = None) -> dict:
    """
    Crea un pedido takeaway con ítems y calcula total (RF-14, RF-15, RF-16).
    CU-03: Realizar Pedido Takeaway.
    """
    if intento or usuario_id is not None:
        checkout = {
            "sede_id": SEDE_TAKEAWAY,
            "modalidad": "RECOJO",
            "invitado_nombre": datos["cliente_nombre"],
            "invitado_telefono": datos["cliente_contacto"],
            "items": [
                {"producto_id": item["platillo_id"], "cantidad": item["cantidad"]}
                for item in datos["items"]
            ],
        }
        if intento:
            existente = recuperar_checkout(checkout, usuario_id, intento)
            if existente:
                return existente
        exigir_sede_activa(SedeDePedidosSql().sede_activa(SEDE_TAKEAWAY))
        return crear_pedido(checkout, usuario_id=usuario_id, intento=intento, contacto_takeaway=True)

    exigir_sede_activa(SedeDePedidosSql().sede_activa(SEDE_TAKEAWAY))
    items = datos.get("items", [])
    if not items:
        raise ServiceError("El pedido debe contener al menos un platillo.", 400)

    items_validados = _validar_items_disponibles(items)
    total = calcular_total_pedido(items_validados)

    codigo = Pedido.generar_codigo()
    while Pedido.query.filter_by(codigo=codigo).first():
        codigo = Pedido.generar_codigo()

    ahora = ahora_columna()
    token_seguimiento = Pedido.generar_token_seguimiento()
    pedido = Pedido(
        codigo=codigo,
        sede_id=SEDE_TAKEAWAY,
        seguimiento_token_hash=Pedido.hash_token_seguimiento(token_seguimiento),
        invitado_nombre=datos["cliente_nombre"],
        invitado_telefono=datos["cliente_contacto"],
        modalidad="RECOJO",
        estado="RECIBIDO",
        estado_pago="PENDIENTE",
        subtotal=total,
        descuento=Decimal("0.00"),
        costo_delivery=Decimal("0.00"),
        total=total,
        estado_cambiado_at=ahora,
    )
    db.session.add(pedido)
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        raise

    for item in items_validados:
        detalle = DetallePedido(
            pedido_id=pedido.id,
            producto_id=item["platillo_id"],
            nombre_producto=item["nombre_producto"],
            cantidad=item["cantidad"],
            precio_unitario=item["precio_unitario"],
        )
        db.session.add(detalle)

    db.session.commit()
    publish("pedido_creado", _datos_evento_pedido(pedido))
    resultado = pedido.to_dict(include_detalles=True)
    # El token solo vive en esta respuesta de creación, nunca en to_dict().
    resultado["token_seguimiento"] = token_seguimiento
    return resultado


def _autorizar_seguimiento_pedido(
    pedido: Pedido,
    *,
    usuario_id: Optional[int] = None,
    rol: Optional[str] = None,
    sede_id: Optional[int] = None,
    token_seguimiento: Optional[str] = None,
) -> None:
    """Autoriza la consulta pública sin revelar pedidos ajenos o inexistentes."""
    autorizado = False
    if usuario_id is not None:
        if rol == "SUPER_ADMIN":
            autorizado = True
        elif rol in ("ADMIN_SEDE", "COCINA"):
            autorizado = sede_id is not None and pedido.sede_id == sede_id
        elif rol == "CLIENTE":
            autorizado = pedido.usuario_id == usuario_id
        elif rol == "MOZO":
            autorizado = (
                pedido.modalidad == "RECOJO" and pedido.usuario_id == usuario_id
                and pedido.sede_id == sede_id
            )
    else:
        autorizado = pedido.validar_token_seguimiento(token_seguimiento)

    if not autorizado:
        # Mismo 404 que un código inexistente: un invitado no puede enumerar pedidos.
        raise ServiceError("Pedido no encontrado.", 404)


def consultar_estado_por_codigo(
    codigo: str,
    *,
    usuario_id: Optional[int] = None,
    rol: Optional[str] = None,
    sede_id: Optional[int] = None,
    token_seguimiento: Optional[str] = None,
) -> dict:
    """Consulta el estado de un pedido por código de seguimiento (RF-19)."""
    pedido = Pedido.query.filter_by(codigo=codigo).first()
    if not pedido:
        raise ServiceError("Código de seguimiento no encontrado.", 404)
    _autorizar_seguimiento_pedido(
        pedido,
        usuario_id=usuario_id,
        rol=rol,
        sede_id=sede_id,
        token_seguimiento=token_seguimiento,
    )
    return pedido.to_dict(include_detalles=True)


def listar_pedidos(
    fecha: Optional[date] = None,
    estado: Optional[str] = None,
    sede_id: Optional[int] = None,
) -> list[dict]:
    """
    Lista pedidos takeaway con filtros (RF-17).
    Si `sede_id` no es `None` (llamante ADMIN_SEDE/COCINA), solo retorna
    pedidos de esa sede (ESC-09).
    """
    query = Pedido.query

    if fecha:
        inicio = datetime.combine(fecha, datetime.min.time())
        fin = datetime.combine(fecha, datetime.max.time())
        query = query.filter(Pedido.created_at.between(inicio, fin))
    if estado:
        query = query.filter_by(estado=estado)
    if sede_id is not None:
        query = query.filter_by(sede_id=sede_id)

    pedidos = query.order_by(Pedido.created_at.desc()).all()
    return [
        {
            "id": p.id,
            "invitado_nombre": p.invitado_nombre,
            "total": float(p.total),
            "estado": p.estado,
            "codigo": p.codigo,
            "created_at": p.created_at.isoformat(),
        }
        for p in pedidos
    ]


def obtener_pedido(pedido_id: int, sede_id: Optional[int] = None) -> dict:
    """Obtiene el detalle completo de un pedido, restringido a `sede_id` si aplica."""
    pedido = db.session.get(Pedido, pedido_id)
    if not pedido:
        raise ServiceError("Pedido no encontrado.", 404)
    verificar_sede(sede_id, pedido.sede_id)
    return pedido.to_dict(include_detalles=True)


def actualizar_estado_pedido(
    pedido_id: int, nuevo_estado: str, sede_id: Optional[int] = None, actor_id=None
) -> dict:
    """
    Actualiza el estado de un pedido takeaway (RF-18, RN-05), restringido a
    `sede_id` si aplica. La cancelación solo es válida desde estado 'RECIBIDO'.
    """
    pedido = db.session.get(Pedido, pedido_id)
    if not pedido:
        raise ServiceError("Pedido no encontrado.", 404)
    verificar_sede(sede_id, pedido.sede_id)

    if nuevo_estado == "CANCELADO" and pedido.estado != "RECIBIDO":
        raise ServiceError(
            "Solo se puede cancelar un pedido en estado 'RECIBIDO'.",
            422,
        )

    if not pedido.puede_transicionar(nuevo_estado):
        raise ServiceError(
            f"Transición de estado inválida: {pedido.estado} → {nuevo_estado}.",
            422,
        )

    estado_anterior = pedido.estado
    pedido.estado = nuevo_estado
    pedido.estado_cambiado_at = ahora_columna()
    if nuevo_estado == "ENTREGADO":
        pedido.entregado_at = pedido.estado_cambiado_at
    db.session.add(
        PedidoHistorialEstado(
            pedido_id=pedido.id,
            estado_anterior=estado_anterior,
            estado_nuevo=nuevo_estado,
            usuario_id=actor_id,
        )
    )
    db.session.commit()
    publish("pedido_estado_cambiado", _datos_evento_pedido(pedido))
    if nuevo_estado == "ENTREGADO":
        registrar_auditoria(
            actor_id, pedido.sede_id, "CAMBIAR_ESTADO", "pedidos", pedido.id,
            datos_antes={"estado": estado_anterior, "entregado_at": None},
            datos_despues={"estado": nuevo_estado, "entregado_at": pedido.entregado_at.isoformat()},
        )
    return {"id": pedido.id, "estado": pedido.estado}


# =============================================================================
# Módulo Pedidos completo (Paso 5) — RF-PED-01 a 07, sobre los mismos modelos.
# =============================================================================


def _generar_codigo_unico() -> str:
    codigo = Pedido.generar_codigo()
    while Pedido.query.filter_by(codigo=codigo).first():
        codigo = Pedido.generar_codigo()
    return codigo


def _validar_items_pedido(items: list[dict], sede_id: int) -> list[dict]:
    """
    Valida existencia, pertenencia a la sede y disponibilidad de cada
    producto del carrito (RF-PED-01, RN-07). No se detiene en el primer
    error: junta todos los problemas y rechaza la creación completa con el
    detalle de cuáles productos fallaron.
    """
    items_validados = []
    problemas = []

    for item in items:
        producto = db.session.get(Producto, item["producto_id"])
        if not producto:
            problemas.append({"producto_id": item["producto_id"], "motivo": "No encontrado."})
            continue
        if producto.sede_id != sede_id:
            problemas.append(
                {
                    "producto_id": item["producto_id"],
                    "motivo": "No pertenece a la sede seleccionada.",
                }
            )
            continue
        if not producto.disponible:
            problemas.append(
                {
                    "producto_id": item["producto_id"],
                    "motivo": f"'{producto.nombre}' no está disponible.",
                }
            )
            continue

        items_validados.append(
            {
                "producto_id": producto.id,
                "nombre_producto": producto.nombre,
                "cantidad": item["cantidad"],
                "precio_unitario": producto.precio,
                "nota": item.get("nota"),
            }
        )

    if problemas:
        raise ServiceError(
            "Uno o más productos no están disponibles para confirmar el pedido.",
            422,
            detalles=problemas,
        )

    return items_validados


def calcular_tiempo_estimado_min(sede_id: int, modalidad: str) -> int:
    """
    RF-PED-06: tiempo base según modalidad (preparación, + envío si es
    DELIVERY) más un incremento por cada pedido activo en cola de la sede
    (RECIBIDO o EN_PREPARACION). Los minutos base salen de `Parametro`
    (sembrados en el Paso 1); el incremento por cola no estaba sembrado, así
    que usa un valor por defecto razonable si no existe.
    """
    base = int(Parametro.get_valor("tiempo_prep_promedio_min", "15"))
    if modalidad == "DELIVERY":
        base += int(Parametro.get_valor("tiempo_delivery_min", "20"))

    incremento_por_pedido = int(Parametro.get_valor("pedido_incremento_min_por_cola", "3"))
    pedidos_en_cola = Pedido.query.filter(
        Pedido.sede_id == sede_id,
        Pedido.estado.in_(("RECIBIDO", "EN_PREPARACION")),
    ).count()

    return base + incremento_por_pedido * pedidos_en_cola


def _datos_evento_pedido(pedido: Pedido, **datos_adicionales) -> dict:
    """Construye el contrato serializable compartido por eventos de pedido."""
    datos = {
        "pedido_id": pedido.id,
        "codigo": pedido.codigo,
        "sede_id": pedido.sede_id,
        "estado": pedido.estado,
        "estado_pago": pedido.estado_pago,
        **datos_adicionales,
    }
    if pedido.modalidad == "EN_MESA":
        datos.update(modalidad="EN_MESA", mesa_id=pedido.mesa_id, mozo_id=pedido.mozo_id)
    return datos


def _nombres_cortos_por_usuario(pedidos: list[Pedido]) -> dict[int, Optional[str]]:
    """Nombre corto de los usuarios registrados de un lote de pedidos, con una sola consulta (sin N+1)."""
    ids = {p.usuario_id for p in pedidos if p.usuario_id and not p.invitado_nombre}
    if not ids:
        return {}
    return {u.id: nombre_corto_cliente(u.nombre) for u in Usuario.query.filter(Usuario.id.in_(ids)).all()}


def _pedido_a_dict_kds(pedido: Pedido, nombres_usuarios: Optional[dict[int, Optional[str]]] = None) -> dict:
    """
    Representación de un pedido para el tablero de cocina (RF-KDS-02):
    número, productos con cantidades y notas, modalidad y tiempo
    transcurrido — nunca precios ni datos de pago (HU-31 CA5, RN-15).
    `cliente_nombre_corto` («Juan P.») es el único dato del cliente que llega a cocina: sin correo, teléfono ni dirección.
    `nombres_usuarios` permite resolver los nombres de todo un lote con una consulta; sin él se resuelve el de este pedido.
    """
    if pedido.invitado_nombre:
        cliente_nombre_corto = nombre_corto_cliente(pedido.invitado_nombre)
    elif pedido.usuario_id:
        if nombres_usuarios is None:
            nombres_usuarios = _nombres_cortos_por_usuario([pedido])
        cliente_nombre_corto = nombres_usuarios.get(pedido.usuario_id)
    else:
        cliente_nombre_corto = None
    referencia_tiempo = pedido.pagado_at or pedido.enviado_cocina_at or pedido.created_at
    tiempo_transcurrido_min = (
        int((ahora_columna() - referencia_tiempo).total_seconds() // 60)
        if referencia_tiempo
        else None
    )
    # Minutos desde el último cambio de estado: el KDS lo usa en «Listo» para ordenar y mostrar «Listo hace N min».
    minutos_en_estado = (
        int((ahora_columna() - pedido.estado_cambiado_at).total_seconds() // 60)
        if pedido.estado_cambiado_at
        else None
    )
    datos = {
        "id": pedido.id,
        "codigo": pedido.codigo,
        "sede_id": pedido.sede_id,
        "estado": pedido.estado,
        "modalidad": pedido.modalidad,
        "tiempo_transcurrido_min": tiempo_transcurrido_min,
        "minutos_en_estado": minutos_en_estado,
        "cliente_nombre_corto": cliente_nombre_corto,
        "items": [
            {"nombre_producto": d.nombre_producto, "cantidad": d.cantidad, "nota": d.nota}
            for d in pedido.detalles
        ],
    }
    if pedido.modalidad == "EN_MESA" and pedido.mesa_id is not None:
        mesa = db.session.get(Mesa, pedido.mesa_id)
        datos["mesa_numero"] = mesa.numero if mesa else None
    return datos


def listar_pedidos_cocina(sede_id: Optional[int] = None) -> list[dict]:
    """
    RF-KDS-01/02/04: pedidos pagados y activos (RECIBIDO/EN_PREPARACION/
    LISTO) de la sede, ordenados por hora de pago — el más antiguo primero.
    Restringido a `sede_id` si aplica (ESC-09, RN-15).
    """
    # Un pedido en mesa entra a cocina al enviarlo, sin pago previo (RN-03, RN-19).
    query = Pedido.query.filter(
        Pedido.estado.in_(("RECIBIDO", "EN_PREPARACION", "LISTO")),
        or_(
            Pedido.estado_pago == "CONFIRMADO",
            and_(Pedido.modalidad == "EN_MESA", Pedido.enviado_cocina_at.isnot(None)),
        ),
    )
    if sede_id is not None:
        query = query.filter_by(sede_id=sede_id)

    pedidos = query.order_by(func.coalesce(Pedido.pagado_at, Pedido.enviado_cocina_at).asc()).all()
    nombres = _nombres_cortos_por_usuario(pedidos)
    return [_pedido_a_dict_kds(p, nombres) for p in pedidos]


def _identidad_checkout(datos, usuario_id, intento):
    actor = str(usuario_id) if usuario_id is not None else "invitado"
    clave = hashlib.sha256(f"raiz:checkout:{actor}:{intento}".encode()).hexdigest()
    huella = hashlib.sha256(json.dumps(datos, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    token = hashlib.sha256(f"raiz:seguimiento:{intento}".encode()).hexdigest() if usuario_id is None else None
    return clave, huella, token


def recuperar_checkout(datos: dict, usuario_id: int | None, intento: str) -> dict | None:
    clave, huella, token = _identidad_checkout(datos, usuario_id, intento)
    pedido = Pedido.query.filter_by(checkout_clave=clave).first()
    if pedido is None:
        return None
    if not hmac.compare_digest(pedido.checkout_huella, huella):
        raise ServiceError("La clave ya pertenece a otro checkout.", 409, codigo="CHECKOUT_CLAVE_REUTILIZADA")
    resultado = pedido.to_dict(include_detalles=True)
    if token:
        resultado["token_seguimiento"] = token
    return resultado


def crear_pedido(
    datos: dict, usuario_id: Optional[int] = None, intento: str | None = None, *, contacto_takeaway: bool = False,
) -> dict:
    """
    Crea un pedido de delivery/recojo (RF-PED-01 a 03, 06).

    `usuario_id` identifica a un cliente autenticado; si es `None`, `datos`
    debe traer los campos de invitado (RF-AUT-06, validados por
    `InvitadoSchema` en la ruta) — nombre/teléfono/email obligatorios.
    """
    sede_id = datos["sede_id"]
    modalidad = datos["modalidad"]

    items_validados = _validar_items_pedido(datos["items"], sede_id)

    subtotal = sum(
        (Decimal(str(item["precio_unitario"])) * item["cantidad"] for item in items_validados),
        Decimal("0.00"),
    ).quantize(Decimal("0.01"))
    descuento = Decimal("0.00")
    cupon_id = None
    cupon_codigo = (datos.get("cupon_codigo") or "").strip()
    if cupon_codigo:
        if usuario_id is None:
            raise ServiceError("Inicia sesión para usar un cupón.", 403, campo="cupon_codigo")
        # Marca el cupón USADO en esta misma transacción (se confirma o se deshace con el pedido).
        try:
            reserva = crear_puerto_cupones().reservar(usuario_id, cupon_codigo, subtotal)
        except ServiceError:
            if intento:
                db.session.rollback()
                existente = recuperar_checkout(datos, usuario_id, intento)
                if existente:
                    return existente
            raise
        descuento, cupon_id = reserva["descuento"], reserva["cupon_id"]
    costo_delivery = (
        Decimal(str(Parametro.get_valor("costo_delivery_fijo", "5.00")))
        if modalidad == "DELIVERY"
        else Decimal("0.00")
    )
    total = (subtotal - descuento + costo_delivery).quantize(Decimal("0.01"))

    ahora = ahora_columna()
    clave, huella, token_seguimiento = _identidad_checkout(datos, usuario_id, intento) if intento else (
        None, None, Pedido.generar_token_seguimiento() if usuario_id is None else None
    )
    pedido = Pedido(
        codigo=_generar_codigo_unico(),
        checkout_clave=clave,
        checkout_huella=huella,
        sede_id=sede_id,
        usuario_id=usuario_id,
        seguimiento_token_hash=(
            Pedido.hash_token_seguimiento(token_seguimiento) if token_seguimiento else None
        ),
        invitado_nombre=datos.get("invitado_nombre") if contacto_takeaway or usuario_id is None else None,
        invitado_telefono=datos.get("invitado_telefono") if contacto_takeaway or usuario_id is None else None,
        invitado_email=None if usuario_id else datos.get("invitado_email"),
        modalidad=modalidad,
        direccion_entrega=datos.get("direccion_entrega"),
        referencia=datos.get("referencia"),
        notas=datos.get("notas"),
        estado="RECIBIDO",
        estado_pago="PENDIENTE",
        subtotal=subtotal,
        descuento=descuento,
        cupon_id=cupon_id,
        costo_delivery=costo_delivery,
        total=total,
        tiempo_estimado_min=calcular_tiempo_estimado_min(sede_id, modalidad),
        estado_cambiado_at=ahora,
    )
    db.session.add(pedido)
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        if intento:
            existente = recuperar_checkout(datos, usuario_id, intento)
            if existente:
                return existente
        raise

    for item in items_validados:
        db.session.add(
            DetallePedido(
                pedido_id=pedido.id,
                producto_id=item["producto_id"],
                nombre_producto=item["nombre_producto"],
                cantidad=item["cantidad"],
                precio_unitario=item["precio_unitario"],
                nota=item.get("nota"),
            )
        )

    db.session.add(
        PedidoHistorialEstado(
            pedido_id=pedido.id,
            estado_anterior=None,
            estado_nuevo="RECIBIDO",
            usuario_id=usuario_id,
        )
    )

    db.session.commit()
    publish("pedido_creado", _datos_evento_pedido(pedido))
    resultado = pedido.to_dict(include_detalles=True)
    if token_seguimiento:
        # Valor crudo de una sola entrega; el modelo nunca lo serializa.
        resultado["token_seguimiento"] = token_seguimiento
    return resultado


def consultar_pedido_por_codigo(
    codigo: str,
    *,
    usuario_id: Optional[int] = None,
    rol: Optional[str] = None,
    sede_id: Optional[int] = None,
    token_seguimiento: Optional[str] = None,
) -> dict:
    """
    GET /api/pedidos/estado/:codigo — RF-PED-05/HU-20: seguimiento en tiempo
    real de un pedido del módulo nuevo (`/api/pedidos`). El cliente con JWT
    solo ve su pedido; el invitado debe presentar su token de seguimiento.

    Incluye el último intento de pago (`ultimo_pago`) para que la pantalla de
    seguimiento pueda mostrar un pago FALLIDO y ofrecer reintentar sin tener
    que esperar un evento de Socket.IO que ya pasó (ej. el cliente recarga la
    página).
    """
    pedido = Pedido.query.filter_by(codigo=codigo).first()
    if not pedido:
        raise ServiceError("Pedido no encontrado.", 404)
    _autorizar_seguimiento_pedido(
        pedido,
        usuario_id=usuario_id,
        rol=rol,
        sede_id=sede_id,
        token_seguimiento=token_seguimiento,
    )

    datos = pedido.to_dict(include_detalles=True)
    ultimo_pago = (
        Pago.query.filter_by(pedido_id=pedido.id).order_by(Pago.created_at.desc(), Pago.id.desc()).first()
    )
    datos["ultimo_pago"] = ultimo_pago.to_dict() if ultimo_pago else None
    datos["devolucion"] = _estado_devolucion(pedido, ultimo_pago)
    # El seguimiento muestra el código del cupón junto al descuento (None si el pedido no usó cupón).
    datos["cupon_codigo"] = (
        db.session.query(Cupon.codigo).filter(Cupon.id == pedido.cupon_id).scalar() if pedido.cupon_id else None
    )
    return datos


def _estado_devolucion(pedido: Pedido, pago: Optional[Pago]) -> Optional[str]:
    """V18: qué ve el cliente de un pedido CANCELADO con pago en línea (None si no aplica).

    EN_CURSO = se está devolviendo automáticamente; DEVUELTA = reembolso real; MANUAL = devuelto a mano por el
    restaurante; MANUAL_PENDIENTE = sin devolución automática posible, el restaurante lo devolverá a mano.
    """
    if pedido.estado != "CANCELADO" or pago is None or pago.canal != "ONLINE":
        return None
    if pago.estado == "REEMBOLSADO":
        return "MANUAL" if pago.mp_refund_id is None else "DEVUELTA"
    if pago.estado == "CONFIRMADO":
        automatico = pago.metodo in ("TARJETA", "YAPE") and pago.por_devolver_alertado_at is None
        return "EN_CURSO" if automatico else "MANUAL_PENDIENTE"
    return None


def _resumen_pedido_cliente(pedido: Pedido) -> dict:
    """Serializa solo los campos que un cliente necesita en su historial."""
    return {
        "id": pedido.id,
        "codigo": pedido.codigo,
        "sede_id": pedido.sede_id,
        "modalidad": pedido.modalidad,
        "estado": pedido.estado,
        "estado_pago": pedido.estado_pago,
        "total": float(pedido.total),
        "created_at": pedido.created_at.isoformat(),
    }


def listar_pedidos_cliente(
    usuario_id: int, pagina: int = 1, por_pagina: int = 10
) -> dict:
    """
    Lista el historial propio del cliente de más reciente a más antiguo.

    La consulta filtra obligatoriamente por el identificador obtenido del JWT.
    El resumen intencionalmente no usa Pedido.to_dict(): ni el hash ni el
    token de seguimiento pueden aparecer en este endpoint.
    """
    paginacion = (
        Pedido.query.filter_by(usuario_id=usuario_id)
        .order_by(Pedido.created_at.desc(), Pedido.id.desc())
        .paginate(page=pagina, per_page=por_pagina, error_out=False)
    )
    return {
        "pedidos": [_resumen_pedido_cliente(pedido) for pedido in paginacion.items],
        "paginacion": {
            "pagina": paginacion.page,
            "por_pagina": paginacion.per_page,
            "total": paginacion.total,
            "total_paginas": paginacion.pages,
        },
    }


def cambiar_estado_pedido(
    pedido_id: int,
    nuevo_estado: str,
    sede_id: Optional[int] = None,
    usuario_id: Optional[int] = None,
    rol: Optional[str] = None,
) -> dict:
    """
    Cambia el estado de un pedido (RF-PED-04, RF-KDS-03/06), restringido a
    `sede_id` si aplica (ADMIN_SEDE/COCINA de esa sede).

    - Solo transiciones hacia adelante, o a CANCELADO desde RECIBIDO/
      EN_PREPARACION/LISTO (`Pedido.TRANSICIONES_VALIDAS`); cualquier otra
      combinación es 400.
    - COCINA puede avanzar hasta LISTO pero no puede marcar ENTREGADO — esa
      transición la registra ADMIN_SEDE/SUPER_ADMIN (RF-KDS-06, HU-33): 403
      si un `rol="COCINA"` la intenta.
    - RECIBIDO → EN_PREPARACION exige `estado_pago == CONFIRMADO`
      (RF-PAG-03); si no, 409 con mensaje claro.
    - Registra la transición en `pedido_historial_estados` y publica el nuevo
      estado después del commit (Socket.IO es un suscriptor secundario).
    """
    if nuevo_estado == "CANCELADO":
        # V18b: con un pago ONLINE confirmado, cancelar es reembolsar + cancelar (atómico). La decisión se toma ANTES de
        # tomar el FOR UPDATE del pedido (lectura sin bloqueo para ubicar el pago): el orden único es pago -> pedido.
        cancelado_con_reembolso = _cancelar_pedido_pagado(pedido_id, sede_id, usuario_id, rol)
        if cancelado_con_reembolso is not None:
            return cancelado_con_reembolso

    # Bloqueo mínimo (HU-30): solo el pedido, para no intercalarse con un reembolso que también lo bloquea.
    pedido = (
        db.session.query(Pedido)
        .options(lazyload(Pedido.detalles))  # solo se bloquea la fila del pedido, no sus líneas
        .filter_by(id=pedido_id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    if not pedido:
        raise ServiceError("Pedido no encontrado.", 404)
    verificar_sede(sede_id, pedido.sede_id)

    if rol == "COCINA" and nuevo_estado == "ENTREGADO":
        raise ServiceError(
            "Cocina no puede marcar un pedido como entregado; lo registra "
            "el administrador de sede (RF-KDS-06).",
            403,
        )

    if rol == "MOZO" and (pedido.modalidad != "EN_MESA" or nuevo_estado != "ENTREGADO"):
        # RN-24: el Mozo solo entrega pedidos en mesa; la cocina sigue siendo de Cocina.
        raise ServiceError("Acceso denegado", 403)

    if not pedido.puede_transicionar(nuevo_estado):
        raise ServiceError(
            f"Transición de estado inválida: {pedido.estado} → {nuevo_estado}.", 400
        )

    if (
        pedido.estado == "RECIBIDO"
        and nuevo_estado == "EN_PREPARACION"
        and pedido.estado_pago != "CONFIRMADO"
        and not (pedido.modalidad == "EN_MESA" and pedido.enviado_cocina_at is not None)
    ):
        raise ServiceError(
            "No se puede pasar a preparación: el pago de este pedido todavía "
            "no está confirmado (RF-PAG-03).",
            409,
        )

    estado_anterior = pedido.estado
    ahora = ahora_columna()
    pedido.estado = nuevo_estado
    pedido.estado_cambiado_at = ahora
    if nuevo_estado == "ENTREGADO":
        pedido.entregado_at = ahora

    db.session.add(
        PedidoHistorialEstado(
            pedido_id=pedido.id,
            estado_anterior=estado_anterior,
            estado_nuevo=nuevo_estado,
            usuario_id=usuario_id,
        )
    )
    db.session.commit()
    publish(
        "pedido_estado_cambiado",
        _datos_evento_pedido(pedido, estado_anterior=estado_anterior),
    )

    if nuevo_estado == "CANCELADO":
        # V18: se pide a Mercado Pago anular los pagos pendientes (best-effort, tras el commit y sin bloqueos).
        from app.modules.pedidos.infrastructure.cancelacion import anular_pagos_pendientes_best_effort

        anular_pagos_pendientes_best_effort(pedido.id)

    if nuevo_estado == "ENTREGADO" and rol in ("ADMIN_SEDE", "SUPER_ADMIN"):
        registrar_auditoria(
            usuario_id, pedido.sede_id, "CAMBIAR_ESTADO", "pedidos", pedido.id,
            datos_antes={"estado": estado_anterior, "entregado_at": None},
            datos_despues={"estado": nuevo_estado, "entregado_at": ahora.isoformat()},
        )

    return pedido.to_dict(include_detalles=True)


def _cancelar_pedido_pagado(
    pedido_id: int, sede_id: Optional[int], usuario_id: Optional[int], rol: Optional[str]
) -> Optional[dict]:
    """V18b: si el pedido tiene un pago ONLINE CONFIRMADO, lo cancela reembolsándolo (ServicioReembolsos, origen
    «admin»). Devuelve None si no hay tal pago (el PATCH sigue su camino de siempre)."""
    pedido = db.session.get(Pedido, pedido_id)
    if not pedido:
        raise ServiceError("Pedido no encontrado.", 404)
    verificar_sede(sede_id, pedido.sede_id)
    if rol == "MOZO":
        raise ServiceError("Acceso denegado", 403)  # RN-24: el Mozo no cancela por esta ruta
    pago_id = (
        db.session.query(Pago.id)
        .filter(Pago.pedido_id == pedido_id, Pago.canal == "ONLINE", Pago.estado == "CONFIRMADO")
        .order_by(Pago.id)
        .limit(1)
        .scalar()
    )
    transicion_valida = pedido.puede_transicionar("CANCELADO")
    estado_actual = pedido.estado
    db.session.rollback()  # sin bloqueos ni transacciones abiertas antes de delegar
    if pago_id is None:
        return None
    if rol == "COCINA":
        raise ServiceError(
            "Un pedido pagado solo puede cancelarlo un administrador, porque requiere reembolso.",
            403,
            codigo="PEDIDO_PAGADO_SOLO_ADMIN",
        )
    if not transicion_valida:
        raise ServiceError(f"Transición de estado inválida: {estado_actual} → CANCELADO.", 400)

    from app.modules.pagos.domain.reembolso import ORIGEN_ADMIN, ErrorReembolso
    from app.modules.pagos.reembolso_bootstrap import crear_servicio_reembolsos

    try:
        crear_servicio_reembolsos().reembolsar(
            pago_id,
            origen=ORIGEN_ADMIN,
            usuario_id=usuario_id,
            sede_alcance=sede_id,
            motivo="Cancelado por el personal",
            exigir_estado_cancelable=True,
        )
    except ErrorReembolso as error:
        mensaje = error.mensaje
        if error.codigo == "METODO_NO_REEMBOLSABLE":
            mensaje = (
                "Este método de pago no admite reembolso automático, por eso el pedido no se canceló. "
                "Gestiona la devolución directamente con el cliente."
            )
        raise ServiceError(mensaje, error.status_code, codigo=error.codigo) from error
    db.session.expire_all()
    cancelado = db.session.get(Pedido, pedido_id)
    return {**cancelado.to_dict(include_detalles=True), "reembolsado": True}


def _con_cliente_nombre(pedidos: list[Pedido]) -> list[dict]:
    """to_dict() de cada pedido más `cliente_nombre` (aditivo): invitado, o el nombre del usuario en una sola consulta."""
    ids = {p.usuario_id for p in pedidos if p.usuario_id and not p.invitado_nombre}
    nombres = {u.id: u.nombre for u in Usuario.query.filter(Usuario.id.in_(ids)).all()} if ids else {}
    resultado = []
    for p in pedidos:
        datos = p.to_dict(include_detalles=False)
        datos["cliente_nombre"] = p.invitado_nombre or nombres.get(p.usuario_id)
        resultado.append(datos)
    return resultado


def listar_pedidos_admin(
    estado: Optional[str] = None,
    estado_pago: Optional[str] = None,
    fecha_desde: Optional[date] = None,
    fecha_hasta: Optional[date] = None,
    sede_id: Optional[int] = None,
    paginacion: Optional[Paginacion] = None,
) -> list[dict] | dict:
    """
    RF-PED-07 / HU-21 CA1: pedidos filtrables por estado, estado de pago y
    rango de fecha, restringidos a `sede_id` si aplica (ESC-09).

    Sin `paginacion` devuelve la lista completa (contrato histórico); con ella,
    `{items, total, page, page_size, pages}` sobre los mismos filtros.
    """
    query = Pedido.query

    if sede_id is not None:
        query = query.filter_by(sede_id=sede_id)
    if estado:
        query = query.filter_by(estado=estado)
    if estado_pago:
        query = query.filter_by(estado_pago=estado_pago)
    if fecha_desde:
        query = query.filter(
            Pedido.created_at >= datetime.combine(fecha_desde, datetime.min.time())
        )
    if fecha_hasta:
        query = query.filter(
            Pedido.created_at <= datetime.combine(fecha_hasta, datetime.max.time())
        )

    query = query.order_by(Pedido.created_at.desc(), Pedido.id.desc())
    if paginacion is None:
        return _con_cliente_nombre(query.all())
    total = query.order_by(None).count()
    pedidos = query.limit(paginacion.page_size).offset(paginacion.desplazamiento).all()
    return pagina_de(_con_cliente_nombre(pedidos), total, paginacion)


def obtener_pedido_admin(pedido_id: int, sede_id: Optional[int] = None) -> dict:
    """
    RF-PED-07 / HU-21 CA2: detalle completo (ítems + historial de estados),
    restringido a `sede_id` si aplica.
    """
    pedido = db.session.get(Pedido, pedido_id)
    if not pedido:
        raise ServiceError("Pedido no encontrado.", 404)
    verificar_sede(sede_id, pedido.sede_id)

    data = pedido.to_dict(include_detalles=True)
    data["historial_estados"] = [
        h.to_dict()
        for h in PedidoHistorialEstado.query.filter_by(pedido_id=pedido.id)
        .order_by(PedidoHistorialEstado.created_at)
        .all()
    ]
    # RF-PED-07 (HU-21 CA2, "datos del cliente"): un pedido de invitado ya
    # trae sus datos en `invitado_*`; uno de cliente registrado solo tiene
    # `usuario_id` en `to_dict()` (por diseño, para no filtrar datos de
    # usuario en endpoints de cliente) — acá sí corresponde mostrarlos.
    usuario = db.session.get(Usuario, pedido.usuario_id) if pedido.usuario_id else None
    data["usuario"] = (
        {"id": usuario.id, "nombre": usuario.nombre, "email": usuario.email, "telefono": usuario.telefono}
        if usuario
        else None
    )
    from app.modules.pagos.domain.reembolso import devolucion_manual_disponible
    # HU-30: el pago en línea que respalda el pedido, para ofrecer (o no) el reembolso en el panel.
    pago = (
        Pago.query.filter(
            Pago.pedido_id == pedido.id, Pago.canal == "ONLINE", Pago.estado.in_(("CONFIRMADO", "REEMBOLSADO"))
        )
        .order_by(Pago.id.desc())
        .first()
    )
    data["pago"] = (
        {
            "id": pago.id,
            "estado": pago.estado,
            "metodo": pago.metodo,
            "monto": float(pago.monto),
            "reembolsado_at": pago.reembolsado_at.isoformat() if pago.reembolsado_at else None,
            "manual": pago.estado == "REEMBOLSADO" and pago.mp_refund_id is None,
            # Cobrado sobre un pedido cancelado y aún no devuelto: se puede reembolsar o registrar la devolución manual.
            "por_devolver": pago.estado == "CONFIRMADO" and pedido.estado == "CANCELADO",
            "devolucion_manual_disponible": devolucion_manual_disponible(
                canal=pago.canal, estado_pago=pago.estado, metodo=pago.metodo,
                estado_pedido=pedido.estado, modalidad=pedido.modalidad,
            ),
            "reembolsable": (
                pago.estado == "CONFIRMADO"
                and pago.metodo in ("TARJETA", "YAPE")
                and pedido.modalidad != "EN_MESA"
            ),
        }
        if pago
        else None
    )
    return data
