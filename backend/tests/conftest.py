# =============================================================================
# backend/tests/conftest.py
# Configuración global de pytest — Raíz Andina
# IS-489 Pruebas y Aseguramiento de Calidad — UNSCH 2026
# =============================================================================

from datetime import date, datetime, time, timedelta

import pytest

from tests.aislamiento import aislar_pytest

# Desde la colección, antes de importar la configuración de Flask.
aislar_pytest()

from app import create_app
from app.extensions import db as _db
from app.models.usuario import Usuario
from app.models.sede import Sede
from app.models.mesa import Mesa
from app.models.categoria import Categoria
from app.models.producto import Producto
from app.models.reserva import Reserva
from app.models.pedido import Pedido
from app.models.detalle_pedido import DetallePedido
from app.models.pedido_historial_estado import PedidoHistorialEstado
from flask_jwt_extended import create_access_token
from app.core.domain.tiempo import ahora_columna, hoy_lima

# ---------------------------------------------------------------------------
# Fixture principal — BD se recrea por cada prueba
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def app():
    """Crea la app Flask con BD SQLite en memoria por cada prueba."""
    aplicacion = create_app("testing")
    with aplicacion.app_context():
        _db.create_all()
        yield aplicacion
        _db.session.remove()
        _db.drop_all()


@pytest.fixture(scope="function")
def db(app):
    """Provee acceso a la BD limpia por cada prueba."""
    return _db


@pytest.fixture(scope="function")
def session(db):
    """Provee la sesión de BD para cada prueba."""
    yield db.session
    db.session.remove()


# ---------------------------------------------------------------------------
# Fixture del cliente HTTP
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def client(app):
    """Cliente HTTP de prueba para endpoints REST."""
    with app.test_client() as cliente:
        yield cliente


# ---------------------------------------------------------------------------
# Fixtures de sedes
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def sede_demo(app, session):
    """Crea una sede de prueba (id=1, usada como sede por defecto)."""
    with app.app_context():
        sede = Sede(
            nombre="Sede Central",
            direccion="Jr. Test 123, Ayacucho",
            telefono="066000000",
            hora_apertura=time(11, 0),
            hora_cierre=time(22, 0),
            activa=True,
        )
        session.add(sede)
        session.commit()
        sede_id = sede.id
    obj = type("SedeSimple", (), {"id": sede_id, "nombre": "Sede Central"})()
    return obj


@pytest.fixture(scope="function")
def sede_otra(app, session):
    """Crea una segunda sede, para probar el aislamiento por sede (ESC-09)."""
    with app.app_context():
        sede = Sede(
            nombre="Sede Otra",
            direccion="Jr. Cusco 456, Ayacucho",
            telefono="066999999",
            hora_apertura=time(11, 0),
            hora_cierre=time(22, 0),
            activa=True,
        )
        session.add(sede)
        session.commit()
        sede_id = sede.id
    obj = type("SedeSimple", (), {"id": sede_id, "nombre": "Sede Otra"})()
    return obj


# ---------------------------------------------------------------------------
# Fixtures de usuarios
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def usuario_admin(app, session):
    """Crea un usuario SUPER_ADMIN en la BD de prueba."""
    with app.app_context():
        admin = Usuario(
            nombre="Admin Prueba", email="admin@prueba.com", rol="SUPER_ADMIN", activo=True
        )
        admin.set_password("Admin123!")
        session.add(admin)
        session.commit()
        return admin


@pytest.fixture(scope="function")
def usuario_recepcionista(app, session, sede_demo):
    """Crea un usuario ADMIN_SEDE (equivalente al antiguo recepcionista) en la BD de prueba."""
    with app.app_context():
        recep = Usuario(
            nombre="Recep Prueba",
            email="recep@prueba.com",
            rol="ADMIN_SEDE",
            sede_id=sede_demo.id,
            activo=True,
        )
        recep.set_password("Recep123!")
        session.add(recep)
        session.commit()
        return recep


@pytest.fixture(scope="function")
def usuario_cocina(app, session, sede_demo):
    """Crea un usuario COCINA de sede_demo."""
    with app.app_context():
        cocina = Usuario(
            nombre="Cocina Prueba",
            email="cocina@prueba.com",
            rol="COCINA",
            sede_id=sede_demo.id,
            activo=True,
        )
        cocina.set_password("Cocina123!")
        session.add(cocina)
        session.commit()
        return cocina


@pytest.fixture(scope="function")
def usuario_cliente(app, session):
    """Crea un usuario CLIENTE (rol final, sin sede) para pedidos autenticados."""
    with app.app_context():
        cliente = Usuario(
            nombre="Cliente Prueba",
            email="cliente@prueba.com",
            rol="CLIENTE",
            activo=True,
        )
        cliente.set_password("Cliente123!")
        session.add(cliente)
        session.commit()
        cliente_id = cliente.id
    # Objeto simple: el ORM expira los atributos tras el commit y el teardown
    # de Flask-SQLAlchemy cierra la sesión al salir del app_context, así que
    # devolver la instancia ORM directamente causaría DetachedInstanceError
    # si algún test lee `.id` fuera de su propio app_context.
    obj = type(
        "UsuarioSimple",
        (),
        {"id": cliente_id, "email": "cliente@prueba.com", "rol": "CLIENTE", "sede_id": None},
    )()
    return obj


@pytest.fixture(scope="function")
def usuario_admin_sede2(app, session, sede_otra):
    """Crea un ADMIN_SEDE de la sede_otra, para probar aislamiento cruzado (ESC-09)."""
    with app.app_context():
        admin2 = Usuario(
            nombre="Admin Sede 2",
            email="admin.sede2@prueba.com",
            rol="ADMIN_SEDE",
            sede_id=sede_otra.id,
            activo=True,
        )
        admin2.set_password("AdminSede2-123!")
        session.add(admin2)
        session.commit()
        admin_id = admin2.id
    # Retornar objeto simple para evitar DetachedInstanceError fuera del app_context
    obj = type(
        "UsuarioSimple",
        (),
        {
            "id": admin_id,
            "email": "admin.sede2@prueba.com",
            "rol": "ADMIN_SEDE",
            "sede_id": sede_otra.id,
        },
    )()
    return obj


@pytest.fixture(scope="function")
def usuario_inactivo(app, session):
    """Crea un usuario inactivo para probar cuenta desactivada."""
    with app.app_context():
        usuario = Usuario(
            nombre="Usuario Inactivo",
            email="inactivo@prueba.com",
            rol="SUPER_ADMIN",
            activo=False,
        )
        usuario.set_password("Pass123!")
        session.add(usuario)
        session.commit()
        return usuario


# ---------------------------------------------------------------------------
# Fixtures de mesas — retornan objeto simple con ID guardado
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def mesa_familiar(app, session, sede_demo):
    """Crea una mesa familiar con capacidad 6."""
    with app.app_context():
        mesa = Mesa(
            sede_id=sede_demo.id,
            numero=1,
            capacidad=6,
            tipo_ocasion="familiar",
            activo=True,
        )
        session.add(mesa)
        session.commit()
        mesa_id = mesa.id
    # Retornar objeto simple para evitar DetachedInstanceError
    obj = type(
        "MesaSimple",
        (),
        {
            "id": mesa_id,
            "sede_id": sede_demo.id,
            "numero": 1,
            "capacidad": 6,
            "tipo_ocasion": "familiar",
            "activo": True,
        },
    )()
    return obj


@pytest.fixture(scope="function")
def mesa_romantica(app, session, sede_demo):
    """Crea una mesa romántica con capacidad 2."""
    with app.app_context():
        mesa = Mesa(
            sede_id=sede_demo.id,
            numero=2,
            capacidad=2,
            tipo_ocasion="romantica",
            activo=True,
        )
        session.add(mesa)
        session.commit()
        mesa_id = mesa.id
    obj = type(
        "MesaSimple",
        (),
        {
            "id": mesa_id,
            "sede_id": sede_demo.id,
            "numero": 2,
            "capacidad": 2,
            "tipo_ocasion": "romantica",
            "activo": True,
        },
    )()
    return obj


@pytest.fixture(scope="function")
def mesa_reunion(app, session, sede_demo):
    """Crea una mesa de reunión con capacidad 10."""
    with app.app_context():
        mesa = Mesa(
            sede_id=sede_demo.id,
            numero=3,
            capacidad=10,
            tipo_ocasion="reunion",
            activo=True,
        )
        session.add(mesa)
        session.commit()
        mesa_id = mesa.id
    obj = type(
        "MesaSimple",
        (),
        {
            "id": mesa_id,
            "sede_id": sede_demo.id,
            "numero": 3,
            "capacidad": 10,
            "tipo_ocasion": "reunion",
            "activo": True,
        },
    )()
    return obj


# ---------------------------------------------------------------------------
# Fixtures de carta digital
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def categoria_pollos(app, session):
    """Crea una categoría de pollos a la brasa."""
    with app.app_context():
        categoria = Categoria(
            nombre="Pollos a la Brasa",
            descripcion="Pollos preparados a la leña",
            orden=1,
            activo=True,
        )
        session.add(categoria)
        session.commit()
        cat_id = categoria.id
    obj = type(
        "CatSimple", (), {"id": cat_id, "nombre": "Pollos a la Brasa", "activo": True}
    )()
    return obj


@pytest.fixture(scope="function")
def platillo_visible(app, session, categoria_pollos, sede_demo):
    """Crea un producto visible con precio 38.50."""
    with app.app_context():
        platillo = Producto(
            sede_id=sede_demo.id,
            nombre="1/4 Pollo a la Brasa",
            descripcion="Cuarto de pollo con papas fritas",
            precio=38.50,
            activo=True,
            categoria_id=categoria_pollos.id,
        )
        session.add(platillo)
        session.commit()
        plat_id = platillo.id
    obj = type(
        "PlatSimple",
        (),
        {
            "id": plat_id,
            "nombre": "1/4 Pollo a la Brasa",
            "precio": 38.50,
            "activo": True,
        },
    )()
    return obj


@pytest.fixture(scope="function")
def platillo_otra_sede(app, session, categoria_pollos, sede_otra):
    """Crea un producto que pertenece a `sede_otra`, para probar aislamiento cruzado."""
    with app.app_context():
        platillo = Producto(
            sede_id=sede_otra.id,
            nombre="Especialidad Sede 2",
            descripcion="Solo disponible en la sede 2",
            precio=30.00,
            activo=True,
            categoria_id=categoria_pollos.id,
        )
        session.add(platillo)
        session.commit()
        plat_id = platillo.id
    obj = type(
        "PlatSimple",
        (),
        {
            "id": plat_id,
            "nombre": "Especialidad Sede 2",
            "precio": 30.00,
            "activo": True,
        },
    )()
    return obj


@pytest.fixture(scope="function")
def platillo_oculto(app, session, categoria_pollos, sede_demo):
    """Crea un producto oculto (activo=False)."""
    with app.app_context():
        platillo = Producto(
            sede_id=sede_demo.id,
            nombre="Promoción Interna",
            descripcion="Solo para admin",
            precio=25.00,
            activo=False,
            categoria_id=categoria_pollos.id,
        )
        session.add(platillo)
        session.commit()
        plat_id = platillo.id
    obj = type(
        "PlatSimple",
        (),
        {
            "id": plat_id,
            "nombre": "Promoción Interna",
            "precio": 25.00,
            "activo": False,
        },
    )()
    return obj


# ---------------------------------------------------------------------------
# Fixtures de reservas
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def reserva_pendiente(app, session, mesa_familiar):
    """Crea una reserva en estado pendiente para mañana."""
    with app.app_context():
        reserva = Reserva(
            cliente_nombre="Carlos Quispe",
            cliente_contacto="987111222",
            fecha=hoy_lima() + timedelta(days=1),
            hora=time(19, 0),
            num_personas=4,
            tipo_ocasion="familiar",
            estado="pendiente",
            codigo_confirmacion="POLL-TEST1",
            mesa_id=mesa_familiar.id,
            sede_id=mesa_familiar.sede_id,
        )
        session.add(reserva)
        session.commit()
        res_id = reserva.id
    obj = type(
        "ResSimple",
        (),
        {"id": res_id, "codigo_confirmacion": "POLL-TEST1", "estado": "pendiente"},
    )()
    return obj


# ---------------------------------------------------------------------------
# Fixtures de takeaway (modelo Pedido / DetallePedido)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def pedido_takeaway(app, session, sede_demo):
    """Crea un pedido en estado RECIBIDO."""
    with app.app_context():
        token_seguimiento = Pedido.generar_token_seguimiento()
        pedido = Pedido(
            codigo="RA-TEST001",
            sede_id=sede_demo.id,
            seguimiento_token_hash=Pedido.hash_token_seguimiento(token_seguimiento),
            invitado_nombre="Juan Pérez",
            invitado_telefono="987654321",
            modalidad="RECOJO",
            estado="RECIBIDO",
            estado_pago="PENDIENTE",
            subtotal=77.00,
            descuento=0,
            costo_delivery=0,
            total=77.00,
            estado_cambiado_at=ahora_columna(),
        )
        session.add(pedido)
        session.commit()
        ped_id = pedido.id
    obj = type(
        "PedSimple",
        (),
        {
            "id": ped_id,
            "codigo": "RA-TEST001",
            "estado": "RECIBIDO",
            "total": 77.00,
            "token_seguimiento": token_seguimiento,
        },
    )()
    return obj


@pytest.fixture(scope="function")
def detalle_pedido(app, session, pedido_takeaway, platillo_visible):
    """Crea un detalle: 2 × 38.50 = 77.00."""
    with app.app_context():
        detalle = DetallePedido(
            pedido_id=pedido_takeaway.id,
            producto_id=platillo_visible.id,
            nombre_producto=platillo_visible.nombre,
            cantidad=2,
            precio_unitario=38.50,
        )
        session.add(detalle)
        session.commit()
        det_id = detalle.id
    obj = type(
        "DetSimple", (), {"id": det_id, "cantidad": 2, "precio_unitario": 38.50}
    )()
    return obj


# ---------------------------------------------------------------------------
# Fixtures del módulo Pedidos (Paso 5, RF-PED-01 a 07)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def pedido_pedidos(app, session, sede_demo, platillo_visible):
    """
    Crea un pedido de invitado en sede_demo, estado RECIBIDO/PENDIENTE, con
    un ítem y su fila inicial de historial — como lo dejaría `crear_pedido`.
    """
    with app.app_context():
        codigo = Pedido.generar_codigo()
        token_seguimiento = Pedido.generar_token_seguimiento()
        pedido = Pedido(
            codigo=codigo,
            sede_id=sede_demo.id,
            seguimiento_token_hash=Pedido.hash_token_seguimiento(token_seguimiento),
            invitado_nombre="Invitado Prueba",
            invitado_telefono="987000000",
            invitado_email="invitado@prueba.com",
            modalidad="RECOJO",
            estado="RECIBIDO",
            estado_pago="PENDIENTE",
            subtotal=38.50,
            descuento=0,
            costo_delivery=0,
            total=38.50,
            tiempo_estimado_min=15,
            estado_cambiado_at=ahora_columna(),
        )
        session.add(pedido)
        session.flush()
        session.add(
            DetallePedido(
                pedido_id=pedido.id,
                producto_id=platillo_visible.id,
                nombre_producto=platillo_visible.nombre,
                cantidad=1,
                precio_unitario=38.50,
            )
        )
        session.add(
            PedidoHistorialEstado(
                pedido_id=pedido.id, estado_anterior=None, estado_nuevo="RECIBIDO"
            )
        )
        session.commit()
        ped_id = pedido.id
    obj = type(
        "PedidoSimple",
        (),
        {
            "id": ped_id,
            "codigo": codigo,
            "sede_id": sede_demo.id,
            "estado": "RECIBIDO",
            "token_seguimiento": token_seguimiento,
        },
    )()
    return obj


@pytest.fixture(scope="function")
def pedido_pedidos_cliente(app, session, sede_demo, platillo_visible, usuario_cliente):
    """Igual que `pedido_pedidos` pero de un cliente autenticado, no invitado."""
    with app.app_context():
        codigo = Pedido.generar_codigo()
        pedido = Pedido(
            codigo=codigo,
            sede_id=sede_demo.id,
            usuario_id=usuario_cliente.id,
            modalidad="RECOJO",
            estado="RECIBIDO",
            estado_pago="PENDIENTE",
            subtotal=38.50,
            descuento=0,
            costo_delivery=0,
            total=38.50,
            tiempo_estimado_min=15,
            estado_cambiado_at=ahora_columna(),
        )
        session.add(pedido)
        session.flush()
        session.add(
            DetallePedido(
                pedido_id=pedido.id,
                producto_id=platillo_visible.id,
                nombre_producto=platillo_visible.nombre,
                cantidad=1,
                precio_unitario=38.50,
            )
        )
        session.add(
            PedidoHistorialEstado(
                pedido_id=pedido.id, estado_anterior=None, estado_nuevo="RECIBIDO"
            )
        )
        session.commit()
        ped_id = pedido.id
    obj = type(
        "PedidoSimple",
        (),
        {
            "id": ped_id,
            "codigo": codigo,
            "sede_id": sede_demo.id,
            "estado": "RECIBIDO",
            "usuario_id": usuario_cliente.id,
        },
    )()
    return obj


@pytest.fixture(scope="function")
def pedido_pedidos_otra_sede(app, session, sede_otra, platillo_otra_sede):
    """Igual que `pedido_pedidos` pero en `sede_otra`, para aislamiento cruzado (ESC-09)."""
    with app.app_context():
        codigo = Pedido.generar_codigo()
        token_seguimiento = Pedido.generar_token_seguimiento()
        pedido = Pedido(
            codigo=codigo,
            sede_id=sede_otra.id,
            seguimiento_token_hash=Pedido.hash_token_seguimiento(token_seguimiento),
            invitado_nombre="Invitado Sede 2",
            invitado_telefono="987111222",
            invitado_email="invitado2@prueba.com",
            modalidad="RECOJO",
            estado="RECIBIDO",
            estado_pago="PENDIENTE",
            subtotal=30.00,
            descuento=0,
            costo_delivery=0,
            total=30.00,
            tiempo_estimado_min=15,
            estado_cambiado_at=ahora_columna(),
        )
        session.add(pedido)
        session.flush()
        session.add(
            DetallePedido(
                pedido_id=pedido.id,
                producto_id=platillo_otra_sede.id,
                nombre_producto=platillo_otra_sede.nombre,
                cantidad=1,
                precio_unitario=30.00,
            )
        )
        session.add(
            PedidoHistorialEstado(
                pedido_id=pedido.id, estado_anterior=None, estado_nuevo="RECIBIDO"
            )
        )
        session.commit()
        ped_id = pedido.id
    obj = type(
        "PedidoSimple",
        (),
        {
            "id": ped_id,
            "codigo": codigo,
            "sede_id": sede_otra.id,
            "estado": "RECIBIDO",
            "token_seguimiento": token_seguimiento,
        },
    )()
    return obj


# ---------------------------------------------------------------------------
# Fixtures de tokens JWT
# ---------------------------------------------------------------------------


def _token_para(usuario) -> dict:
    """Genera el header Authorization con un token JWT para `usuario`, con las
    mismas claims que produce `auth_service.autenticar_usuario` (rol + sede_id)."""
    token = create_access_token(
        identity=str(usuario.id),
        additional_claims={
            "user_id": usuario.id,
            "email": usuario.email,
            "rol": usuario.rol,
            "sede_id": usuario.sede_id,
        },
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="function")
def token_admin(app, usuario_admin):
    """Genera token JWT para el administrador (SUPER_ADMIN, sede_id=None)."""
    with app.app_context():
        from app.models.usuario import Usuario

        admin = Usuario.query.filter_by(email="admin@prueba.com").first()
        return _token_para(admin)


@pytest.fixture(scope="function")
def token_recepcionista(app, usuario_recepcionista):
    """Genera token JWT para el recepcionista (rol ADMIN_SEDE, sede_demo)."""
    with app.app_context():
        from app.models.usuario import Usuario

        recep = Usuario.query.filter_by(email="recep@prueba.com").first()
        return _token_para(recep)


@pytest.fixture(scope="function")
def token_admin_sede2(app, usuario_admin_sede2):
    """Genera token JWT para el ADMIN_SEDE de `sede_otra`."""
    with app.app_context():
        from app.models.usuario import Usuario

        admin2 = Usuario.query.filter_by(email="admin.sede2@prueba.com").first()
        return _token_para(admin2)


@pytest.fixture(scope="function")
def token_cocina(app, usuario_cocina):
    """Genera token JWT para el usuario COCINA."""
    with app.app_context():
        from app.models.usuario import Usuario

        cocina = Usuario.query.filter_by(email="cocina@prueba.com").first()
        return _token_para(cocina)


@pytest.fixture(scope="function")
def token_cliente(app, usuario_cliente):
    """Genera token JWT para el usuario CLIENTE (pedido autenticado)."""
    with app.app_context():
        from app.models.usuario import Usuario

        cliente = Usuario.query.filter_by(email="cliente@prueba.com").first()
        return _token_para(cliente)


# ---------------------------------------------------------------------------
# Fixtures de payloads
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def datos_reserva_valida():
    """Payload válido para crear una reserva."""
    return {
        "cliente_nombre": "Pedro Rojas",
        "cliente_contacto": "912345678",
        "fecha": str(hoy_lima() + timedelta(days=2)),
        "hora": "20:00",
        "num_personas": 4,
        "tipo_ocasion": "familiar",
    }


@pytest.fixture(scope="function")
def datos_pedido_valido(platillo_visible):
    """Payload válido para crear un pedido takeaway."""
    return {
        "cliente_nombre": "María Torres",
        "cliente_contacto": "987333444",
        "items": [{"platillo_id": platillo_visible.id, "cantidad": 2}],
    }


# ---------------------------------------------------------------------------
# Atención en mesa (ADR-13): cuentas de Mozo
# ---------------------------------------------------------------------------


def _crear_mozo(session, email, sede_id):
    mozo = Usuario(nombre=f"Mozo {email}", email=email, rol="MOZO", sede_id=sede_id, activo=True)
    mozo.set_password("Mozo123!")
    session.add(mozo)
    session.commit()
    return mozo


@pytest.fixture(scope="function")
def token_mozo(app, session, sede_demo):
    """JWT de un Mozo de sede_demo."""
    with app.app_context():
        return _token_para(_crear_mozo(session, "mozo1@prueba.com", sede_demo.id))


@pytest.fixture(scope="function")
def token_mozo2(app, session, sede_demo):
    """JWT de un segundo Mozo de la misma sede (dueño de cuenta distinto)."""
    with app.app_context():
        return _token_para(_crear_mozo(session, "mozo2@prueba.com", sede_demo.id))


@pytest.fixture(scope="function")
def token_mozo_sede2(app, session, sede_otra):
    """JWT de un Mozo de sede_otra."""
    with app.app_context():
        return _token_para(_crear_mozo(session, "mozo.sede2@prueba.com", sede_otra.id))


@pytest.fixture(scope="function")
def reloj_13h(monkeypatch):
    """Congela el reloj de Lima a las 13:00 de hoy: evita pruebas dependientes de la medianoche."""
    from datetime import datetime, time as hora

    from app.core.domain import tiempo

    fijo = datetime.combine(tiempo.hoy_lima(), hora(13, 0), tzinfo=tiempo.ZONA_LIMA)
    monkeypatch.setattr(tiempo, "ahora_lima", lambda: fijo)
    monkeypatch.setattr("app.core.infrastructure.clock.ahora_lima", lambda: fijo)
    return fijo


# ---------------------------------------------------------------------------
# Fidelización: segundo cliente para probar el aislamiento entre clientes
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def token_cliente2(app, session):
    """JWT de un segundo CLIENTE."""
    with app.app_context():
        cliente = Usuario(nombre="Otro Cliente", email="otro.cliente@prueba.com", rol="CLIENTE", activo=True)
        cliente.set_password("Cliente123!")
        session.add(cliente)
        session.commit()
        return _token_para(cliente)
