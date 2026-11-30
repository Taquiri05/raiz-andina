"""Exporta e importa exclusivamente datos de catálogo para la demostración."""
import argparse
from datetime import date, datetime, timedelta
from decimal import Decimal
from getpass import getpass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit

import pymysql

ORIGEN = "raiz_andina_dev"
DESTINO = "raiz_andina"
REVISION = "d4a9c1e7b3f2"
TABLAS = {
    "sedes": ("id nombre direccion hora_apertura hora_cierre activa created_at updated_at", "id"),
    "categorias": ("id sede_id nombre descripcion orden activo", "id"),
    "productos": (
        "id sede_id nombre descripcion precio imagen_url imagen_public_id activo "
        "agotado_manual agotado_auto categoria_id created_at updated_at",
        "id",
    ),
    "mesa": ("id sede_id numero capacidad tipo_ocasion activo", "id"),
    "sede_portadas": ("id sede_id url public_id orden created_at", "id"),
    "insumos": ("id sede_id nombre unidad stock_actual stock_minimo activo categoria created_at updated_at", "id"),
    "recetas": ("producto_id insumo_id cantidad", "producto_id insumo_id"),
    "producto_etiquetas": ("producto_id etiqueta", "producto_id etiqueta"),
    "recomendaciones_dia": ("id sede_id producto_id fecha", "id"),
    "parametros": ("id sede_id clave valor updated_at", "id"),
    "catalogo_cupones": (
        "id nombre puntos_requeridos tipo_descuento valor monto_minimo_pedido vigencia_dias nivel_minimo activo",
        "id",
    ),
}
PARAMETROS = frozenset("""
pedido_alerta_min pedido_pago_expira_min pago_conciliacion_min tiempo_prep_promedio_min
tiempo_delivery_min costo_delivery_fijo pedido_incremento_min_por_cola reserva_duracion_min
reserva_tolerancia_min reserva_anticipacion_min lista_espera_ventana_min lista_espera_max_activas
puntos_por_sol nivel_plata_min nivel_oro_min multiplicador_plata multiplicador_oro
""".split())
SECRETO = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:AKIA|ASIA)[A-Z0-9]{16}"
    r"|(?:ghp_|github_pat_)[A-Za-z0-9_]{24,}|(?:APP_USR|TEST)-[0-9]{6,}-[A-Za-z0-9-]{12,}"
    r"|eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+"
    r"|[a-z][a-z0-9+.-]*://[^/\s:@]+:[^/\s@]+@"
    r"|[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}",
    re.IGNORECASE,
)


def exigir(condicion, mensaje):
    if not condicion:
        raise ValueError(mensaje)


def scalar(cursor, sql, args=None):
    cursor.execute(sql, args)
    row = cursor.fetchone()
    return row[0]


def validar_conexion(cursor, base, destino):
    cursor.execute("SELECT DATABASE(), VERSION(), @@SESSION.foreign_key_checks, @@SESSION.sql_mode")
    actual, version, claves, modo = cursor.fetchone()
    exigir(actual == base and claves == 1, "Esquema inesperado o claves foráneas deshabilitadas.")
    exigir(version.startswith("8.4." if destino else ("8.0.", "8.4.")), "Versión de MySQL fuera de alcance.")
    if destino:
        cursor.execute("SHOW SESSION STATUS LIKE 'Ssl_cipher'")
        exigir(cursor.fetchone()[1] and "STRICT" in modo, "RDS requiere TLS y modo SQL estricto.")
    cursor.execute("SELECT version_num FROM alembic_version")
    exigir(tuple(cursor.fetchall()) == ((REVISION,),), "Revisión Alembic distinta de la prevista.")
    cursor.execute(
        "SELECT TABLE_NAME, ENGINE FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE()"
    )
    motores = dict(cursor.fetchall())
    exigir(all(motores.get(t) == "InnoDB" for t in TABLAS), "Falta una tabla o el motor no es InnoDB.")


def serializar(valor):
    if isinstance(valor, datetime):
        return valor.isoformat(sep=" ")
    if isinstance(valor, (Decimal, date, timedelta)):
        return str(valor)
    if valor is None or type(valor) in (str, int):
        return valor
    raise ValueError("La exportación contiene un tipo MySQL no previsto.")


def leer(cursor, tabla):
    columnas, orden = (campo.split() for campo in TABLAS[tabla])
    elegibles = sorted(PARAMETROS) if tabla == "parametros" else None
    clause = " WHERE clave IN (" + ", ".join(["%s"] * len(elegibles)) + ")" if elegibles else ""
    cursor.execute(
        f"SELECT {', '.join(columnas)} FROM {tabla}{clause} ORDER BY {', '.join(orden)}",
        elegibles,
    )
    return [dict(zip(columnas, map(serializar, row))) for row in cursor.fetchall()]


def validar_imagen(url, public_id):
    if url is not None:
        partes = urlsplit(url)
        exigir(
            partes.scheme == "https" and partes.netloc == "res.cloudinary.com"
            and not partes.query and not partes.fragment
            and re.match(r"^/[a-zA-Z0-9_-]+/image/upload/", partes.path)
            and not re.search(r"(?:^|/)s--[^/]+--(?:/|$)|auth[_-]?token", unquote(partes.path), re.I),
            "Una referencia de imagen no es una URL pública Cloudinary admitida.",
        )
    if public_id is not None:
        exigir(
            url is not None and re.fullmatch(r"[\w./-]+", public_id) and ".." not in public_id.split("/"),
            "Se detectó un public_id Cloudinary inesperado.",
        )


def validar(datos):
    exigir(
        isinstance(datos, dict)
        and set(datos) == {"formato", "origen", "revision", "tablas"}
        and (datos["formato"], datos["origen"], datos["revision"]) == (1, ORIGEN, REVISION)
        and isinstance(datos["tablas"], dict) and set(datos["tablas"]) == set(TABLAS),
        "Paquete o revisión no reconocidos.",
    )
    tablas = datos["tablas"]
    exigir(all(tablas[t] for t in ("sedes", "categorias", "productos", "mesa")),
           "Falta contenido en una tabla principal.")
    claves = {}
    for tabla, (columnas, pk) in TABLAS.items():
        filas = tablas[tabla]
        exigir(isinstance(filas, list), f"Filas inválidas en {tabla}.")
        claves[tabla] = set()
        for fila in filas:
            exigir(isinstance(fila, dict) and set(fila) == set(columnas.split()),
                   f"Columnas inesperadas en {tabla}.")
            exigir(all(v is None or type(v) in (str, int) for v in fila.values())
                   and not any(SECRETO.search(v) for v in fila.values() if isinstance(v, str)),
                   f"Valor inesperado o posible dato sensible en {tabla}.")
            key = tuple(fila[c] for c in pk.split())
            exigir(None not in key and key not in claves[tabla], f"Clave inválida o repetida en {tabla}.")
            claves[tabla].add(key)
            if tabla == "parametros":
                exigir(fila["clave"] in PARAMETROS and isinstance(fila["valor"], str)
                       and re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,4})?", fila["valor"]),
                       "Se encontró un parámetro operativo no permitido.")
            if tabla == "productos":
                validar_imagen(fila["imagen_url"], fila["imagen_public_id"])
            if tabla == "sede_portadas":
                exigir(fila["url"] is not None, "Portada sin URL.")
                validar_imagen(fila["url"], fila["public_id"])

    for tabla, filas in tablas.items():
        for fila in filas:
            for campo, padre in (
                ("sede_id", "sedes"), ("categoria_id", "categorias"),
                ("producto_id", "productos"), ("insumo_id", "insumos"),
            ):
                if fila.get(campo) is not None:
                    exigir((fila[campo],) in claves[padre], f"Referencia huérfana en {tabla}.{campo}.")
    categorias = {f["id"]: f["sede_id"] for f in tablas["categorias"]}
    productos = {f["id"]: f["sede_id"] for f in tablas["productos"]}
    insumos = {f["id"]: f["sede_id"] for f in tablas["insumos"]}
    exigir(all(categorias[f["categoria_id"]] in (None, f["sede_id"]) for f in tablas["productos"]),
           "Hay productos con categoría de otra sede.")
    exigir(all(productos[f["producto_id"]] == f["sede_id"] for f in tablas["recomendaciones_dia"]),
           "Hay recomendaciones con producto de otra sede.")
    exigir(all(productos[f["producto_id"]] == insumos[f["insumo_id"]] for f in tablas["recetas"]),
           "Hay recetas con un insumo de otra sede.")
    return tablas


def resumen(tablas):
    for tabla, filas in tablas.items():
        print(f"{tabla}: {len(filas)} filas")


def exportar(conexion, archivo):
    with conexion.cursor() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        cursor.execute("START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY")
        validar_conexion(cursor, ORIGEN, False)
        datos = {"formato": 1, "origen": ORIGEN, "revision": REVISION,
                 "tablas": {tabla: leer(cursor, tabla) for tabla in TABLAS}}
        tablas = validar(datos)
    conexion.rollback()
    contenido = (json.dumps(datos, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    with archivo.open("xb") as destino:
        destino.write(contenido)
    resumen(tablas)
    print("SHA-256:", sha256(contenido).hexdigest())


def importar(conexion, tablas):
    with conexion.cursor() as cursor:
        exigir(scalar(cursor, "SELECT GET_LOCK('raiz-andina-demo-import', 5)") == 1,
               "Ya hay una importación en ejecución.")
        try:
            validar_conexion(cursor, DESTINO, True)
            for tabla in TABLAS:
                exigir(scalar(cursor, f"SELECT COUNT(*) FROM {tabla}") == 0,
                       f"La tabla {tabla} ya contiene datos.")
            for tabla, filas in tablas.items():
                if not filas:
                    continue
                columnas = TABLAS[tabla][0].split()
                valores = [tuple(fila[c] for c in columnas) for fila in filas]
                # Se conserva el catálogo. Los estados operativos derivados se reinician.
                extras = {
                    "mesa": (("estado",), ("LIBRE",)),
                    "productos": (("calificacion_promedio", "calificacion_total"), (0, 0)),
                }.get(tabla)
                if extras:
                    columnas.extend(extras[0])
                    valores = [fila + extras[1] for fila in valores]
                cursor.executemany(
                    f"INSERT INTO {tabla} ({', '.join(columnas)}) VALUES "
                    f"({', '.join(['%s'] * len(columnas))})", valores,
                )
            for tabla, filas in tablas.items():
                exigir(scalar(cursor, f"SELECT COUNT(*) FROM {tabla}") == len(filas)
                       and leer(cursor, tabla) == filas,
                       f"No coincide el contenido importado de {tabla}.")
            conexion.commit()
        except Exception:
            conexion.rollback()
            raise
        finally:
            cursor.execute("SELECT RELEASE_LOCK('raiz-andina-demo-import')")
    resumen(tablas)
    print("Importación confirmada.")


def conectar(args, destino):
    host = args.host.lower()
    opciones = {}
    if destino:
        exigir(re.fullmatch(r"[a-z0-9.-]+\.us-east-2\.rds\.amazonaws\.com", host)
               and args.puerto == 3306, "El destino debe ser el endpoint regional RDS en 3306.")
        exigir(args.ca.is_file(), "Falta el bundle CA oficial de RDS.")
        opciones = {"ssl_ca": str(args.ca), "ssl_verify_cert": True, "ssl_verify_identity": True}
    else:
        exigir(host in {"localhost", "127.0.0.1", "::1"}, "El origen debe ser local.")
    exigir(args.usuario.lower() not in {"root", "admin", "raiz_app", "raiz_migrator"},
           "Usar la cuenta dedicada del procedimiento.")
    if getattr(args, "contrasena_stdin", False):
        exigir(not sys.stdin.isatty(), "La contraseña debe llegar por la entrada estándar privada.")
        password = sys.stdin.buffer.read().decode("utf-8")
        exigir(bool(password), "La entrada privada no recibió una contraseña.")
    else:
        exigir(sys.stdin.isatty(), "Abrir una consola interactiva para ingresar la contraseña.")
        password = getpass("Contraseña de MySQL: ")
    try:
        conexion = pymysql.connect(
            host=host, port=args.puerto, user=args.usuario, password=password,
            charset="utf8mb4", autocommit=False,
            connect_timeout=8, read_timeout=30, write_timeout=30, **opciones,
        )
    except pymysql.MySQLError as error:
        if error.args[:1] == (1045,):
            raise ValueError(
                f"MySQL {host}:{args.puerto} rechazó la autenticación (1045). "
                "Verificar la cuenta TCP en ese servidor antes de reintentar."
            ) from None
        raise
    try:
        conexion.select_db(DESTINO if destino else ORIGEN)
    except pymysql.MySQLError as error:
        conexion.close()
        if error.args[:1] == (1044,):
            raise ValueError("Autenticación correcta. MySQL denegó acceso al esquema (1044).") from None
        if error.args[:1] == (1049,):
            raise ValueError("Autenticación correcta. El esquema esperado no existe (1049).") from None
        raise
    return conexion


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="accion", required=True)
    for nombre in ("exportar", "validar", "importar"):
        cmd = cmds.add_parser(nombre)
        cmd.add_argument("archivo", type=Path)
        if nombre != "exportar":
            cmd.add_argument("--sha256", required=True)
        if nombre != "validar":
            cmd.add_argument("--host", default="127.0.0.1" if nombre == "exportar" else None,
                             required=nombre == "importar")
            cmd.add_argument("--puerto", type=int, default=3306)
            cmd.add_argument("--usuario", required=True)
        if nombre == "exportar":
            cmd.add_argument("--contrasena-stdin", action="store_true",
                             help="Recibir UTF-8 exacto por una entrada privada, sin salto final.")
        if nombre == "importar":
            cmd.add_argument("--ca", type=Path, required=True)
            cmd.add_argument("--aplicar", action="store_true", required=True)
    args = parser.parse_args()
    raiz = Path(__file__).resolve().parents[2]
    exigir(not args.archivo.resolve().is_relative_to(raiz), "Guardar el paquete fuera del repositorio.")
    if args.accion == "exportar":
        with conectar(args, False) as conexion:
            exportar(conexion, args.archivo)
    else:
        contenido = args.archivo.read_bytes()
        exigir(sha256(contenido).hexdigest() == args.sha256.lower(), "SHA-256 del paquete incorrecto.")
        tablas = validar(json.loads(contenido))
        if args.accion == "validar":
            resumen(tablas)
        else:
            with conectar(args, True) as conexion:
                importar(conexion, tablas)


if __name__ == "__main__":
    try:
        main()
    except pymysql.MySQLError as error:
        code = error.args[0] if error.args and isinstance(error.args[0], int) else "desconocido"
        raise SystemExit(f"MySQL rechazó la operación (código {code}).") from None
    except json.JSONDecodeError:
        raise SystemExit("El paquete JSON no es válido.") from None
    except ValueError as error:
        raise SystemExit(str(error)) from None
    except OSError:
        raise SystemExit("No se pudo acceder al archivo o a la conexión.") from None
