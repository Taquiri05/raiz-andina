"""Seed de datos iniciales — Raíz Andina (Paso 1, MVP).

Carga:
  - 3 sedes (placeholders, ver .kiro/specs/database.md §9 — direcciones a
    confirmar más adelante sin afectar el resto del sistema).
  - 7 categorías del menú (database.md §3.3).
  - Un puñado de productos por sede (Paso 9), para que la carta pública
    tenga algo real que mostrar — sin esto, GET /api/categorias devuelve
    las 7 categorías vacías y no hay forma de probar RF-MEN-01/02 a mano.
  - Parámetros globales del sistema (database.md §3.1).
  - 1 usuario SUPER_ADMIN, 1 ADMIN_SEDE, 1 COCINA y 1 MOZO por cada sede.

En producción NO se crean los usuarios de demostración (contraseñas públicas en este archivo): el seed
solo carga datos base. Para forzarlos fuera de un despliegue real (CI, Compose) se define PERMITIR_SEED_DEMO=1;
nunca debe definirse en producción. El primer SUPER_ADMIN de producción se crea con SEED_SUPERADMIN_EMAIL y
SEED_SUPERADMIN_PASSWORD (ver docs/despliegue.md); la contraseña no se imprime.

Uso:
    python seed.py
"""
import os
from datetime import time

from app import create_app
from app.extensions import db
from app.models.categoria import Categoria
from app.models.fidelizacion import CatalogoCupon
from app.models.mesa import Mesa
from app.models.parametro import Parametro
from app.models.producto import Producto
from app.models.sede import Sede
from app.models.usuario import Usuario

SEDES = [
    {
        "nombre": "Sede 1",
        "direccion": "Jr. Lima 123, Ayacucho",
        "telefono": "966111111",
    },
    {
        "nombre": "Sede 2",
        "direccion": "Jr. Arequipa 456, Ayacucho",
        "telefono": "966222222",
    },
    {
        "nombre": "Sede 3",
        "direccion": "Av. Mariscal Cáceres 789, Ayacucho",
        "telefono": "966333333",
    },
]

CATEGORIAS = [
    "Platos Criollos",
    "Chifas",
    "Alitas",
    "Tallarines",
    "Caldos",
    "Bebidas",
    "Postres",
]

PRODUCTOS = [
    {
        "categoria": "Platos Criollos",
        "nombre": "Puca Picante",
        "descripcion": "Papa amarilla en salsa de maní y ají panca, con chicharrón de cerdo.",
        "precio": "18.00",
    },
    {
        "categoria": "Platos Criollos",
        "nombre": "Mondongo Ayacuchano",
        "descripcion": "Mote pelado con carne de res y menudencia, receta tradicional ayacuchana.",
        "precio": "22.00",
        # Uno de los productos queda agotado a propósito: sirve para probar
        # la disponibilidad real de la carta (RF-MEN-02) sin tener que
        # mutar datos a mano antes de cada prueba manual o E2E.
        "agotado_manual": True,
    },
    {
        "categoria": "Caldos",
        "nombre": "Caldo de Mote",
        "descripcion": "Caldo contundente de mote con carne y hierbabuena, ideal para el frío andino.",
        "precio": "15.00",
    },
    {
        "categoria": "Bebidas",
        "nombre": "Chicha Morada",
        "descripcion": "Chicha morada casera con piña, membrillo y canela.",
        "precio": "8.00",
    },
    {
        "categoria": "Bebidas",
        "nombre": "Frutillada",
        "descripcion": "Bebida fermentada de fresa, especialidad ayacuchana.",
        "precio": "10.00",
    },
    {
        "categoria": "Postres",
        "nombre": "Mazamorra de Calabaza",
        "descripcion": "Mazamorra dulce de calabaza con canela y clavo de olor.",
        "precio": "7.00",
    },
]

MESAS = [
    {"numero": 1, "capacidad": 2, "tipo_ocasion": "romantica"},
    {"numero": 2, "capacidad": 4, "tipo_ocasion": "familiar"},
    {"numero": 3, "capacidad": 6, "tipo_ocasion": "familiar"},
    {"numero": 4, "capacidad": 10, "tipo_ocasion": "reunion"},
]

PARAMETROS_GLOBALES = [
    ("pedido_alerta_min", "15", "RF-PED-11"),
    ("pedido_pago_expira_min", "30", "RN-03"),
    ("pago_conciliacion_min", "5", "RF-PAG-04"),
    ("tiempo_prep_promedio_min", "15", "RF-PED-06"),
    ("tiempo_delivery_min", "20", "RF-PED-06"),
    ("costo_delivery_fijo", "5.00", "RF-PED-02"),
    ("pedido_incremento_min_por_cola", "3", "RF-PED-06"),
    ("reserva_duracion_min", "90", "RN-11, RN-20, RN-21"),
    ("reserva_tolerancia_min", "15", "HU-39 CA3"),
    ("reserva_anticipacion_min", "60", "RN-12, HU-36 CA4"),
    ("lista_espera_ventana_min", "15", "HU-38 CA2"),
    ("lista_espera_max_activas", "3", "HU-38"),
    ("puntos_por_sol", "1", "RN-08"),
    ("nivel_plata_min", "500", "RN-09"),
    ("nivel_oro_min", "1500", "RN-09"),
    ("multiplicador_plata", "1.25", "RN-09"),
    ("multiplicador_oro", "1.5", "RN-09"),
]

PASSWORD_SUPER_ADMIN = "SuperAdmin123!"
PASSWORD_ADMIN_SEDE = "AdminSede123!"
PASSWORD_COCINA = "Cocina123!"
PASSWORD_MOZO = "Mozo123!"


def seed_sedes() -> list[Sede]:
    sedes = []
    for datos in SEDES:
        sede = Sede.query.filter_by(nombre=datos["nombre"]).first()
        if not sede:
            sede = Sede(
                nombre=datos["nombre"],
                direccion=datos["direccion"],
                telefono=datos["telefono"],
                hora_apertura=time(11, 0),
                hora_cierre=time(22, 0),
                activa=True,
            )
            db.session.add(sede)
            print(f"  + Sede creada: {datos['nombre']}")
        else:
            print(f"  = Sede ya existía: {datos['nombre']}")
        sedes.append(sede)
    db.session.commit()
    return sedes


def seed_categorias(sedes: list[Sede]) -> None:
    """Las 7 categorías iniciales en CADA sede (cada sede puede luego configurar las suyas)."""
    for sede in sedes:
        for orden, nombre in enumerate(CATEGORIAS, start=1):
            if not Categoria.query.filter_by(sede_id=sede.id, nombre=nombre).first():
                db.session.add(Categoria(sede_id=sede.id, nombre=nombre, orden=orden, activo=True))
                print(f"  + Categoría creada: {nombre} ({sede.nombre})")
            else:
                print(f"  = Categoría ya existía: {nombre} ({sede.nombre})")
    db.session.commit()


def seed_productos(sedes: list[Sede]) -> None:
    for sede in sedes:
        categorias_por_nombre = {c.nombre: c for c in Categoria.query.filter_by(sede_id=sede.id).all()}
        for datos in PRODUCTOS:
            existente = Producto.query.filter_by(sede_id=sede.id, nombre=datos["nombre"]).first()
            if existente:
                print(f"  = Producto ya existía: {datos['nombre']} ({sede.nombre})")
                continue
            categoria = categorias_por_nombre[datos["categoria"]]
            db.session.add(
                Producto(
                    sede_id=sede.id,
                    categoria_id=categoria.id,
                    nombre=datos["nombre"],
                    descripcion=datos["descripcion"],
                    precio=datos["precio"],
                    activo=True,
                    agotado_manual=datos.get("agotado_manual", False),
                )
            )
            print(f"  + Producto creado: {datos['nombre']} ({sede.nombre})")
    db.session.commit()


def seed_mesas(sedes: list[Sede]) -> None:
    """Crea mesas operativas con numeracion repetible por sede."""
    for sede in sedes:
        for datos in MESAS:
            existente = Mesa.query.filter_by(
                sede_id=sede.id, numero=datos["numero"]
            ).first()
            if existente:
                print(f"  = Mesa {datos['numero']} ya existe ({sede.nombre})")
                continue
            db.session.add(Mesa(sede_id=sede.id, activo=True, **datos))
            print(f"  + Mesa {datos['numero']} creada ({sede.nombre})")
    db.session.commit()


CATALOGO_CUPONES = [
    # (nombre, puntos, tipo, valor, monto_minimo, vigencia_dias, nivel_minimo)
    ("S/ 5 de descuento", 100, "MONTO", "5.00", "20.00", 30, "BRONCE"),
    ("S/ 10 de descuento", 180, "MONTO", "10.00", "40.00", 30, "BRONCE"),
    ("10 % de descuento", 250, "PORCENTAJE", "10.00", "30.00", 45, "PLATA"),
    ("20 % de descuento", 450, "PORCENTAJE", "20.00", "50.00", 45, "ORO"),
]


def seed_catalogo_cupones() -> None:
    for nombre, puntos, tipo, valor, minimo, dias, nivel in CATALOGO_CUPONES:
        if CatalogoCupon.query.filter_by(nombre=nombre).first():
            print(f"  = Cupón ya existía: {nombre}")
            continue
        db.session.add(CatalogoCupon(
            nombre=nombre, puntos_requeridos=puntos, tipo_descuento=tipo, valor=valor,
            monto_minimo_pedido=minimo, vigencia_dias=dias, nivel_minimo=nivel, activo=True,
        ))
        print(f"  + Cupón de catálogo creado: {nombre}")
    db.session.commit()


def seed_parametros() -> None:
    for clave, valor, descripcion in PARAMETROS_GLOBALES:
        parametro = Parametro.query.filter_by(clave=clave, sede_id=None).first()
        if not parametro:
            db.session.add(
                Parametro(sede_id=None, clave=clave, valor=valor, descripcion=descripcion)
            )
            print(f"  + Parámetro creado: {clave}={valor}")
        else:
            print(f"  = Parámetro ya existía: {clave}")
    db.session.commit()


def seed_demo_permitido(entorno: str | None, permitir: str | None) -> bool:
    """Los usuarios de demostración no se crean en producción salvo PERMITIR_SEED_DEMO=1 (CI/Compose)."""
    if entorno != "production":
        return True
    return str(permitir or "").strip().lower() in ("1", "true", "yes")


def seed_superadmin_inicial(email: str | None, password: str | None) -> bool:
    """Producción: crea el primer SUPER_ADMIN con variables de entorno; sin ambas no hace nada."""
    email, password = (email or "").strip().lower(), password or ""
    if not email or not password:
        print("  = Sin SEED_SUPERADMIN_EMAIL/SEED_SUPERADMIN_PASSWORD: no se crea ningún usuario.")
        return False
    if Usuario.query.filter_by(email=email).first():
        print("  = El SUPER_ADMIN inicial ya existía.")
        return False
    admin = Usuario(nombre="Super Administrador", email=email, rol="SUPER_ADMIN", sede_id=None, activo=True)
    admin.set_password(password)
    db.session.add(admin)
    db.session.commit()
    print("  + SUPER_ADMIN inicial creado (la contraseña no se muestra).")
    return True


def seed_usuarios(sedes: list[Sede]) -> None:
    super_admin = Usuario.query.filter_by(email="superadmin@raizandina.pe").first()
    if not super_admin:
        super_admin = Usuario(
            nombre="Super Administrador",
            email="superadmin@raizandina.pe",
            rol="SUPER_ADMIN",
            sede_id=None,
            activo=True,
        )
        super_admin.set_password(PASSWORD_SUPER_ADMIN)
        db.session.add(super_admin)
        print(f"  + SUPER_ADMIN creado: superadmin@raizandina.pe / {PASSWORD_SUPER_ADMIN}")
    else:
        print("  = SUPER_ADMIN ya existía: superadmin@raizandina.pe")
    db.session.commit()

    for i, sede in enumerate(sedes, start=1):
        email_admin = f"admin.sede{i}@raizandina.pe"
        admin_sede = Usuario.query.filter_by(email=email_admin).first()
        if not admin_sede:
            admin_sede = Usuario(
                nombre=f"Admin {sede.nombre}",
                email=email_admin,
                rol="ADMIN_SEDE",
                sede_id=sede.id,
                activo=True,
            )
            admin_sede.set_password(PASSWORD_ADMIN_SEDE)
            db.session.add(admin_sede)
            print(f"  + ADMIN_SEDE creado: {email_admin} / {PASSWORD_ADMIN_SEDE}")
        else:
            print(f"  = ADMIN_SEDE ya existía: {email_admin}")

        email_cocina = f"cocina.sede{i}@raizandina.pe"
        cocina = Usuario.query.filter_by(email=email_cocina).first()
        if not cocina:
            cocina = Usuario(
                nombre=f"Cocina {sede.nombre}",
                email=email_cocina,
                rol="COCINA",
                sede_id=sede.id,
                activo=True,
            )
            cocina.set_password(PASSWORD_COCINA)
            db.session.add(cocina)
            print(f"  + COCINA creado: {email_cocina} / {PASSWORD_COCINA}")
        else:
            print(f"  = COCINA ya existía: {email_cocina}")

        email_mozo = f"mozo.sede{i}@raizandina.pe"
        mozo = Usuario.query.filter_by(email=email_mozo).first()
        if not mozo:
            mozo = Usuario(
                nombre=f"Mozo {sede.nombre}",
                email=email_mozo,
                rol="MOZO",
                sede_id=sede.id,
                activo=True,
            )
            mozo.set_password(PASSWORD_MOZO)
            db.session.add(mozo)
            print(f"  + MOZO creado: {email_mozo} / {PASSWORD_MOZO}")
        else:
            print(f"  = MOZO ya existía: {email_mozo}")

    db.session.commit()


def main() -> None:
    app = create_app(os.getenv("FLASK_ENV", "development"))
    with app.app_context():
        print("Sedes:")
        sedes = seed_sedes()
        print("Categorías:")
        seed_categorias(sedes)
        print("Productos:")
        seed_productos(sedes)
        print("Mesas:")
        seed_mesas(sedes)
        print("Parámetros globales:")
        seed_parametros()
        print("Catálogo de cupones:")
        seed_catalogo_cupones()
        print("Usuarios:")
        if seed_demo_permitido(app.config.get("ENTORNO"), os.getenv("PERMITIR_SEED_DEMO")):
            seed_usuarios(sedes)
        else:
            print("  Entorno de producción: no se crean los usuarios de demostración.")
            seed_superadmin_inicial(os.getenv("SEED_SUPERADMIN_EMAIL"), os.getenv("SEED_SUPERADMIN_PASSWORD"))
        print("\nSeed completado.")


if __name__ == "__main__":
    main()
