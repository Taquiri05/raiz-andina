"""Prueba funcional: subir una imagen a Cloudinary a través de la API desplegada en AWS.

    python scripts/probar_subida_aws.py [--sede ID] [--base URL]

Pide en consola, sin mostrarlas, las credenciales de un administrador (SUPER_ADMIN o ADMIN_SEDE). Pasos: comprueba
la API; anota la huella de todas las imágenes publicadas; tras escribir SUBIR, agrega una portada de prueba a una
sede con cupo; comprueba su URL; quita de la sede únicamente esa portada; y verifica que la galería vuelva a su estado
inicial y que ninguna imagen anterior haya cambiado. No borra ni reemplaza recursos: la imagen de prueba permanece en
Cloudinary. Guarda un resultado sin credenciales ni tokens fuera del repositorio. Termina con 0 si todo cumple.
"""
import argparse
import hashlib
import json
import struct
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from getpass import getpass
from pathlib import Path
from urllib.parse import urlsplit

BASES = ("https://dl9cymohxfjxq.cloudfront.net", "https://api.raiz-andina.com")
ORIGEN = "https://raiz-andina-33q.pages.dev"
CARPETA = "/raiz-andina/portadas/"
MAXIMO_PORTADAS = 5
RESULTADO = Path.home() / "raiz-cloudinary-aws.json"


class PruebaError(RuntimeError):
    pass


def imagen_de_prueba(ancho: int = 320, alto: int = 180) -> bytes:
    """PNG liso, generado sin dependencias."""
    def bloque(tipo: bytes, datos: bytes) -> bytes:
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))

    filas = (b"\x00" + bytes((196, 98, 45)) * ancho) * alto
    return (b"\x89PNG\r\n\x1a\n" + bloque(b"IHDR", struct.pack(">IIBBBBB", ancho, alto, 8, 2, 0, 0, 0))
            + bloque(b"IDAT", zlib.compress(filas)) + bloque(b"IEND", b""))


def es_imagen_publica(url) -> bool:
    partes = urlsplit(url or "")
    return partes.scheme == "https" and partes.netloc == "res.cloudinary.com"


class Api:
    """Cliente mínimo. El token solo viaja a la base elegida; las redirecciones se rechazan."""

    def __init__(self, base: str, sesion) -> None:
        self.base, self.sesion, self.token = base, sesion, None

    def pedir(self, metodo: str, ruta: str, esperado: int = 200, **opciones):
        cabeceras = {"Origin": ORIGEN}
        if self.token:
            cabeceras["Authorization"] = f"Bearer {self.token}"
        respuesta = self.sesion.request(metodo, self.base + ruta, headers=cabeceras, timeout=60,
                                        allow_redirects=False, **opciones)
        try:
            cuerpo = respuesta.json()
        except ValueError:
            cuerpo = None
        if respuesta.status_code != esperado:
            codigo = cuerpo.get("codigo") or cuerpo.get("error") if isinstance(cuerpo, dict) else ""
            raise PruebaError(f"{metodo} {ruta}: HTTP {respuesta.status_code} {str(codigo)[:120]}")
        return cuerpo

    def huella(self, url: str):
        """SHA-256 del recurso público, sin credenciales; None si no se entrega como imagen."""
        respuesta = self.sesion.get(url, timeout=60)
        if respuesta.status_code != 200 or not respuesta.headers.get("Content-Type", "").startswith("image/"):
            return None
        return hashlib.sha256(respuesta.content).hexdigest()


def urls_publicadas(api: Api, sedes: list[dict]) -> set[str]:
    urls = {foto["url"] for sede in sedes for foto in sede.get("portadas") or []}
    for sede in sedes:
        platillos = api.pedir("GET", f"/api/platillos?sede_id={sede['id']}")
        filas = platillos if isinstance(platillos, list) else platillos.get("items", [])
        urls |= {p.get("imagen_url") for p in filas}
    return {u for u in urls if es_imagen_publica(u)}


def huellas(api: Api, urls) -> dict:
    ordenadas = sorted(urls)
    with ThreadPoolExecutor(max_workers=8) as grupo:
        return dict(zip(ordenadas, grupo.map(api.huella, ordenadas)))


def elegir_sede(api: Api, sedes: list[dict], usuario: dict, pedida: int | None) -> tuple[int, list[dict]]:
    propia = usuario.get("sede_id") if usuario.get("rol") == "ADMIN_SEDE" else None
    if pedida and propia and pedida != propia:
        raise PruebaError("Esta cuenta solo administra su propia sede.")
    candidatas = [pedida or propia] if (pedida or propia) else [s["id"] for s in sedes]
    for sede_id in candidatas:
        fotos = api.pedir("GET", f"/api/sedes/{sede_id}/portadas")
        if len(fotos) < MAXIMO_PORTADAS:
            return sede_id, fotos
    raise PruebaError("No hay una sede con cupo para una portada de prueba.")


def ejecutar(api: Api, credenciales: dict, *, confirmar, sede: int | None = None) -> dict:
    resultado = {"fecha_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "base": api.base,
                 "controles": {}}
    controles = resultado["controles"]
    api.pedir("GET", "/api/health/ready")
    controles["api_lista"] = True
    sesion = api.pedir("POST", "/api/auth/login", json=credenciales)
    api.token, usuario = sesion["access_token"], sesion["usuario"]
    resultado["rol"] = usuario.get("rol")
    try:
        if usuario.get("rol") not in ("SUPER_ADMIN", "ADMIN_SEDE"):
            raise PruebaError("La cuenta no es de un administrador.")
        sedes = api.pedir("GET", "/api/sedes")
        sede_id, antes = elegir_sede(api, sedes, usuario, sede)
        resultado.update(sede=sede_id, portadas_antes=len(antes))
        previas = huellas(api, urls_publicadas(api, sedes))
        legibles = {u: h for u, h in previas.items() if h}
        resultado.update(imagenes_publicadas=len(previas), imagenes_legibles=len(legibles))
        if confirmar(f"Escribe SUBIR para agregar una portada de prueba a la sede {sede_id}: ") != "SUBIR":
            raise PruebaError("Sin confirmación: no se escribió nada.")

        archivo = {"imagen": ("prueba-despliegue.png", imagen_de_prueba(), "image/png")}
        despues = api.pedir("POST", f"/api/sedes/{sede_id}/portadas", esperado=201, files=archivo)
        nuevas = [f for f in despues if f["id"] not in {a["id"] for a in antes}]
        if len(nuevas) != 1:
            raise PruebaError("No se identificó una única portada nueva; revisa la galería a mano.")
        nueva = nuevas[0]
        resultado.update(portada_prueba=nueva["id"], url_prueba=nueva["url"])
        try:
            controles["subida"] = True
            controles["url_en_carpeta_del_proyecto"] = es_imagen_publica(nueva["url"]) and CARPETA in nueva["url"]
            controles["url_nueva_distinta"] = nueva["url"] not in previas
            controles["imagen_entregada"] = api.huella(nueva["url"]) is not None
        finally:
            try:
                finales = api.pedir("DELETE", f"/api/sedes/{sede_id}/portadas/{nueva['id']}")
            except PruebaError as error:
                controles["galeria_restaurada"] = False
                print(f"No se pudo quitar la portada de prueba {nueva['id']} de la sede {sede_id}: {error}")
            else:
                controles["galeria_restaurada"] = (
                    [(f["id"], f["url"]) for f in finales] == [(f["id"], f["url"]) for f in antes])
        controles["recurso_conservado_tras_quitarla"] = api.huella(nueva["url"]) is not None
        actuales = huellas(api, legibles)
        cambiadas = [u for u, h in legibles.items() if actuales.get(u) != h]
        resultado["imagenes_anteriores_cambiadas"] = len(cambiadas)
        controles["imagenes_anteriores_intactas"] = bool(legibles) and not cambiadas
    finally:
        try:
            api.pedir("POST", "/api/auth/logout", json={"refresh_token": sesion.get("refresh_token")})
            resultado["sesion_cerrada"] = True
        except PruebaError:
            resultado["sesion_cerrada"] = False
    resultado["cumple"] = all(controles.values()) and "imagenes_anteriores_intactas" in controles
    return resultado


def main(argumentos=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", choices=BASES, default=BASES[0])
    parser.add_argument("--sede", type=int)
    args = parser.parse_args(argumentos)
    if not sys.stdin.isatty():
        print("Ejecútalo en una consola interactiva propia: pide las credenciales sin mostrarlas.")
        return 2
    import requests

    print(f"API: {args.base}. Credenciales de un administrador (no se mostrarán).")
    credenciales = {"email": getpass("Correo: ").strip(), "password": getpass("Contraseña: ")}
    try:
        resultado = ejecutar(Api(args.base, requests.Session()), credenciales, confirmar=input, sede=args.sede)
    except PruebaError as error:
        resultado = {"cumple": False, "base": args.base, "motivo": str(error)}
        print(error)
    except requests.RequestException as error:
        resultado = {"cumple": False, "base": args.base, "motivo": type(error).__name__}
        print(f"Fallo de red ({type(error).__name__}). Revisa la galería de la sede antes de repetir.")
    finally:
        credenciales.clear()
    RESULTADO.write_text(json.dumps(resultado, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for nombre, valor in resultado.get("controles", {}).items():
        print(f"  [{'OK' if valor else 'NO'}] {nombre.replace('_', ' ')}")
    print(f"Imágenes anteriores comprobadas: {resultado.get('imagenes_legibles', 0)}. Resultado en {RESULTADO}")
    print("RESULTADO: CUMPLE" if resultado["cumple"] else "RESULTADO: NO CUMPLE")
    return 0 if resultado["cumple"] else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
