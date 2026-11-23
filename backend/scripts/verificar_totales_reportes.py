"""Checks HU-49 against raw SQL, only in raiz_andina_e2e.

Run from backend/:

    .\\venv\\Scripts\\python.exe scripts\\verificar_totales_reportes.py

The script never writes. Its SQL does not reuse report services or their
domain rules, so it detects a disagreement with documented D1/D4 finance rules.
"""
from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy import text

BASE_E2E = "raiz_andina_e2e"
HOSTS_LOCALES = frozenset({"localhost", "127.0.0.1", "::1"})


class VerificacionNoPermitida(RuntimeError):
    """A guard stopped this checker outside E2E."""


def verificar_resguardos(*, entorno: str, host: str | None, conexion) -> None:
    if entorno == "production":
        raise VerificacionNoPermitida("Checker refuses to run with FLASK_ENV=production.")
    if (host or "").lower() not in HOSTS_LOCALES:
        raise VerificacionNoPermitida("MySQL host is not local.")
    if conexion.execute(text("SELECT DATABASE()")).scalar_one() != BASE_E2E:
        raise VerificacionNoPermitida("Connection does not target raiz_andina_e2e.")


def _normalizar_decimal(valor) -> str:
    return f"{Decimal(str(valor or 0)):.2f}"


def _sql_resumen(conexion, desde: date, hasta: date, sede_id: int | None = None) -> dict:
    """Independent calculation: valid payments, first payment and D1 exclusions."""
    parametros = {"inicio": desde.isoformat(), "fin": (hasta + timedelta(days=1)).isoformat()}
    sede = ""
    if sede_id is not None:
        sede = " AND p.sede_id = :sede_id"
        parametros["sede_id"] = sede_id

    # D1 raw SQL: no pedido.estado_pago, no pedido.created_at, and no refunded,
    # pending-return or cancelled-order payments counted as sales.
    ventas = conexion.execute(
        text(
            f"""
            WITH pagos_validos AS (
                SELECT pa.id, pa.pedido_id, pa.monto, pa.confirmado_at
                FROM pagos pa
                JOIN pedidos p ON p.id = pa.pedido_id
                WHERE pa.estado = 'CONFIRMADO'
                  AND pa.confirmado_at IS NOT NULL
                  AND pa.por_devolver_alertado_at IS NULL
                  AND p.estado <> 'CANCELADO'{sede}
            ),
            primeros AS (
                SELECT pedido_id, MIN(confirmado_at) AS confirmado_at
                FROM pagos_validos
                GROUP BY pedido_id
            )
            SELECT
                COALESCE(SUM(CASE WHEN confirmado_at >= :inicio AND confirmado_at < :fin THEN monto ELSE 0 END), 0) AS ventas_netas,
                (SELECT COUNT(*) FROM primeros WHERE confirmado_at >= :inicio AND confirmado_at < :fin) AS cantidad_ventas
            FROM pagos_validos
            """
        ),
        parametros,
    ).mappings().one()
    reembolsos = conexion.execute(
        text(
            f"""
            SELECT COUNT(*) AS cantidad, COALESCE(SUM(pa.monto), 0) AS monto
            FROM pagos pa JOIN pedidos p ON p.id = pa.pedido_id
            WHERE pa.estado = 'REEMBOLSADO'
              AND pa.reembolsado_at >= :inicio AND pa.reembolsado_at < :fin{sede}
            """
        ),
        parametros,
    ).mappings().one()
    cancelados = conexion.execute(
        text(
            f"""
            SELECT COUNT(*) AS cantidad
            FROM pedidos p
            WHERE p.estado = 'CANCELADO'
              AND p.estado_cambiado_at >= :inicio AND p.estado_cambiado_at < :fin{sede}
            """
        ),
        parametros,
    ).mappings().one()
    cantidad = int(ventas["cantidad_ventas"] or 0)
    monto = Decimal(str(ventas["ventas_netas"] or 0))
    return {
        "ventas_netas": _normalizar_decimal(monto),
        "cantidad_ventas": cantidad,
        "ticket_promedio": _normalizar_decimal(monto / cantidad if cantidad else 0),
        "reembolsos": {"cantidad": int(reembolsos["cantidad"] or 0), "monto": _normalizar_decimal(reembolsos["monto"])},
        "cancelados": {"cantidad": int(cancelados["cantidad"] or 0)},
    }


def _respuesta_api(app, usuario, desde: date, hasta: date, sede_id: int | None = None) -> dict:
    from flask_jwt_extended import create_access_token

    token = create_access_token(
        identity=str(usuario.id),
        additional_claims={"rol": usuario.rol, "sede_id": usuario.sede_id},
    )
    parametros = {"desde": desde.isoformat(), "hasta": hasta.isoformat()}
    if sede_id is not None:
        parametros["sede_id"] = sede_id
    respuesta = app.test_client().get(
        "/api/admin/reportes/ventas",
        query_string=parametros,
        headers={"Authorization": f"Bearer {token}"},
    )
    if respuesta.status_code != 200:
        raise AssertionError(f"API returned {respuesta.status_code}: {respuesta.get_json()}")
    return respuesta.get_json()["resumen"]


def _productos_api(app, usuario, desde: date, hasta: date) -> list[dict]:
    """Lee la proyección de productos sin reutilizar reglas del dominio."""
    from flask_jwt_extended import create_access_token

    token = create_access_token(
        identity=str(usuario.id),
        additional_claims={"rol": usuario.rol, "sede_id": usuario.sede_id},
    )
    respuesta = app.test_client().get(
        "/api/admin/reportes/ventas",
        query_string={"desde": desde.isoformat(), "hasta": hasta.isoformat()},
        headers={"Authorization": f"Bearer {token}"},
    )
    if respuesta.status_code != 200:
        raise AssertionError(f"API returned {respuesta.status_code}: {respuesta.get_json()}")
    return respuesta.get_json()["por_producto"]


def _sql_productos_consolidados(conexion, desde: date, hasta: date) -> list[dict]:
    """D1/D2 en SQL independiente; el consolidado agrupa detalles por nombre."""
    filas = conexion.execute(
        text(
            """
            WITH pagos_validos AS (
                SELECT pa.id, pa.pedido_id, pa.confirmado_at
                FROM pagos pa
                JOIN pedidos p ON p.id = pa.pedido_id
                WHERE pa.estado = 'CONFIRMADO'
                  AND pa.confirmado_at IS NOT NULL
                  AND pa.por_devolver_alertado_at IS NULL
                  AND p.estado <> 'CANCELADO'
            ),
            primeros AS (
                SELECT pedido_id, confirmado_at,
                       ROW_NUMBER() OVER (PARTITION BY pedido_id ORDER BY confirmado_at, id) AS posicion
                FROM pagos_validos
            )
            SELECT d.nombre_producto AS nombre,
                   COALESCE(SUM(d.cantidad), 0) AS unidades,
                   COALESCE(SUM(d.cantidad * d.precio_unitario), 0) AS subtotal
            FROM primeros primero
            JOIN pedido_detalles d ON d.pedido_id = primero.pedido_id
            WHERE primero.posicion = 1
              AND primero.confirmado_at >= :inicio
              AND primero.confirmado_at < :fin
            GROUP BY d.nombre_producto
            ORDER BY subtotal DESC, nombre ASC
            LIMIT 10
            """
        ),
        {"inicio": desde.isoformat(), "fin": (hasta + timedelta(days=1)).isoformat()},
    ).mappings().all()
    return [
        {
            "producto_id": None,
            "nombre": fila["nombre"] or "Producto sin nombre",
            "unidades": int(fila["unidades"] or 0),
            "subtotal": _normalizar_decimal(fila["subtotal"]),
        }
        for fila in filas
    ]


def _sql_productos_por_unidades_sede(conexion, desde: date, hasta: date, sede_id: int) -> list[dict]:
    """Ranking independiente D1 para el distintivo virtual de una sede.

    A diferencia de la tabla global del dashboard, aquí se conserva el ID del
    producto: «más vendido» es una decisión por sede y desempata por el menor
    ``producto_id``. Solo entran productos activos, igual que en la carta.
    """
    filas = conexion.execute(
        text(
            """
            WITH pagos_validos AS (
                SELECT pa.id, pa.pedido_id, pa.confirmado_at
                FROM pagos pa
                JOIN pedidos p ON p.id = pa.pedido_id
                WHERE p.sede_id = :sede_id
                  AND pa.estado = 'CONFIRMADO'
                  AND pa.confirmado_at IS NOT NULL
                  AND pa.por_devolver_alertado_at IS NULL
                  AND p.estado <> 'CANCELADO'
            ),
            primeros AS (
                SELECT pedido_id, confirmado_at,
                       ROW_NUMBER() OVER (PARTITION BY pedido_id ORDER BY confirmado_at, id) AS posicion
                FROM pagos_validos
            )
            SELECT d.producto_id, MAX(d.nombre_producto) AS nombre,
                   COALESCE(SUM(d.cantidad), 0) AS unidades
            FROM primeros primero
            JOIN pedido_detalles d ON d.pedido_id = primero.pedido_id
            JOIN productos pr ON pr.id = d.producto_id
            WHERE primero.posicion = 1
              AND pr.sede_id = :sede_id
              AND pr.activo = 1
              AND primero.confirmado_at >= :inicio
              AND primero.confirmado_at < :fin
            GROUP BY d.producto_id
            ORDER BY unidades DESC, d.producto_id ASC
            """
        ),
        {"sede_id": sede_id, "inicio": desde.isoformat(), "fin": (hasta + timedelta(days=1)).isoformat()},
    ).mappings().all()
    return [
        {"producto_id": int(fila["producto_id"]), "nombre": fila["nombre"], "unidades": int(fila["unidades"] or 0)}
        for fila in filas
    ]


def _producto_marcado_en_carta(app, sede_id: int) -> list[int]:
    """Lee el resultado público; no reutiliza la proyección de reportes."""
    respuesta = app.test_client().get("/api/categorias", query_string={"sede_id": sede_id})
    if respuesta.status_code != 200:
        raise AssertionError(f"Carta sede {sede_id}: API={respuesta.status_code}: {respuesta.get_json()}")
    return [
        producto["id"]
        for categoria in respuesta.get_json()
        for producto in categoria["platillos"]
        if "MAS_VENDIDO" in (producto.get("etiquetas") or [])
    ]


def comprobar_mas_vendido(app, conexion, hoy: date) -> None:
    """Cruza D1 SQL, el puerto de ranking y la etiqueta pública por sede."""
    from app.models.sede import Sede

    desde = hoy - timedelta(days=29)
    servicio = app.extensions["consulta_mas_vendidos"]
    sedes = Sede.query.order_by(Sede.id).limit(3).all()
    if len(sedes) != 3:
        raise AssertionError(f"Dataset E2E esperado: 3 sedes; encontradas={len(sedes)}")

    print("MAS_VENDIDO_30_DIAS: sede | esperado (unidades) | marcado")
    for sede in sedes:
        ranking_sql = _sql_productos_por_unidades_sede(conexion, desde, hoy, sede.id)
        if not ranking_sql:
            raise AssertionError(f"Sede {sede.id}: el dataset grande no produjo ventas D1 activas.")
        esperado = ranking_sql[0]
        ranking_servicio = servicio.productos_mas_vendidos(sede.id, hoy)
        marcados = _producto_marcado_en_carta(app, sede.id)
        if not ranking_servicio or ranking_servicio[0] != esperado["producto_id"]:
            raise AssertionError(
                f"Sede {sede.id}: ranking D1={ranking_servicio}; SQL esperado={esperado}"
            )
        if marcados != [esperado["producto_id"]]:
            raise AssertionError(
                f"Sede {sede.id}: carta marcada={marcados}; SQL esperado={esperado}"
            )
        print(
            f"MAS_VENDIDO_30_DIAS: {sede.nombre} | "
            f"{esperado['nombre']} ({esperado['unidades']}) | {esperado['nombre']}"
        )


def comprobar(app, conexion, hoy: date) -> None:
    from app.models.usuario import Usuario

    super_admin = Usuario.query.filter_by(rol="SUPER_ADMIN").first()
    admins = Usuario.query.filter_by(rol="ADMIN_SEDE").order_by(Usuario.id).all()
    if super_admin is None or not admins:
        raise AssertionError("E2E seed must include SUPER_ADMIN and ADMIN_SEDE.")

    for dias in (30, 90):
        desde = hoy - timedelta(days=dias - 1)
        esperado = _sql_resumen(conexion, desde, hoy)
        obtenido = _respuesta_api(app, super_admin, desde, hoy)
        if obtenido != esperado:
            raise AssertionError(f"SUPER_ADMIN {dias} dias: API={obtenido}; SQL={esperado}")
        productos_esperados = _sql_productos_consolidados(conexion, desde, hoy)
        productos_obtenidos = _productos_api(app, super_admin, desde, hoy)
        if productos_obtenidos != productos_esperados:
            raise AssertionError(
                f"SUPER_ADMIN productos {dias} dias: API={productos_obtenidos}; SQL={productos_esperados}"
            )
        print(f"SUPER_ADMIN {dias} dias: OK")

    for admin in admins:
        esperado = _sql_resumen(conexion, hoy, hoy, admin.sede_id)
        obtenido = _respuesta_api(app, admin, hoy, hoy)
        if obtenido != esperado:
            raise AssertionError(f"ADMIN_SEDE {admin.sede_id}: API={obtenido}; SQL={esperado}")
        print(f"ADMIN_SEDE sede {admin.sede_id}: OK")

    dorado = _respuesta_api(app, super_admin, hoy, hoy)
    esperado_dorado = {
        "ventas_netas": "162.00",
        "cantidad_ventas": 9,
        "ticket_promedio": "18.00",
        "reembolsos": {"cantidad": 2, "monto": "26.00"},
        "cancelados": {"cantidad": 2},
    }
    if dorado != esperado_dorado:
        raise AssertionError(f"Golden set: API={dorado}; expected={esperado_dorado}")
    print("Golden set today: OK")
    comprobar_mas_vendido(app, conexion, hoy)


def main() -> int:
    raiz = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(raiz))
    os.chdir(raiz)
    os.environ["DB_NAME_OVERRIDE"] = BASE_E2E
    os.environ["USE_FAKE_REDIS"] = "1"
    from app import create_app
    from app.core.domain.tiempo import hoy_lima
    from app.extensions import db

    if os.getenv("FLASK_ENV", "development") == "production":
        print("GUARD: Checker refuses to run with FLASK_ENV=production.")
        return 3
    app = create_app("development")
    try:
        with app.app_context():
            conexion = db.session.connection()
            verificar_resguardos(
                entorno=os.getenv("FLASK_ENV", "development"),
                host=db.engine.url.host,
                conexion=conexion,
            )
            comprobar(app, conexion, hoy_lima())
        print("VERIFICACION_REPORTES: CUMPLIDA")
        return 0
    except (VerificacionNoPermitida, AssertionError) as error:
        print(f"VERIFICACION_REPORTES: FALLIDA: {error}")
        return 3


if __name__ == "__main__":
    sys.exit(main())
