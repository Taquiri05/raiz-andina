"""Autoriza una clave restringida de Cloudinary sobre la carpeta del proyecto y comprueba lectura y subida.

    python scripts/autorizar_clave_cloudinary.py [--inventario <archivo.json>]

La clave nueva y la nube salen de la configuración local (CLOUDINARY_*). La clave Root se pide en consola sin
mostrarla y solo vive en memoria. Pasos: lista las imágenes con Root; tras escribir APLICAR, asigna a la clave nueva
el rol de carpeta «Contributor» (ver y añadir; no reemplazar ni borrar) sobre `raiz-andina`; comprueba que la clave
nueva las lee; sube una imagen mínima nueva sin sobrescribir; y confirma que ninguna anterior cambió. Nunca borra,
renombra ni sobrescribe, y no desactiva ninguna clave. La imagen de prueba permanece. Termina con 0 si todo cumple.
"""
import argparse
import base64
import json
import sys
import uuid
from getpass import getpass
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
CARPETA_PROYECTO = "raiz-andina"
CARPETA_PRUEBA = "raiz-andina/productos"
ROL = "cld::role::folder::contributor"
API = "https://api.cloudinary.com/v1_1"
# PNG de 1x1 píxel.
IMAGEN_PRUEBA = ("data:image/png;base64,"
                 "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")


class ErrorCloudinary(RuntimeError):
    pass


class Cuenta:
    """Llamadas a la Admin API con una clave; las credenciales viajan en la cabecera, nunca en la URL."""

    def __init__(self, nube: str, clave: str, secreto: str, sesion=None, subir=None):
        import requests

        self.nube, self.clave, self._secreto = nube, clave, secreto
        self._sesion = sesion or requests.Session()
        self._subir = subir

    def pedir(self, metodo: str, ruta: str, **opciones) -> dict:
        try:
            respuesta = self._sesion.request(metodo, f"{API}/{self.nube}/{ruta}", auth=(self.clave, self._secreto),
                                             timeout=30, **opciones)
            cuerpo = respuesta.json()
        except Exception as error:  # noqa: BLE001
            raise ErrorCloudinary(f"{metodo} {ruta}: {type(error).__name__}") from None
        if respuesta.status_code >= 300:
            detalle = str((cuerpo.get("error") or {}).get("message", ""))[:200]
            for sensible in (self.clave, self._secreto):
                detalle = detalle.replace(sensible, "***")
            raise ErrorCloudinary(f"{metodo} {ruta}: HTTP {respuesta.status_code} {detalle}")
        return cuerpo

    def paginas(self, ruta: str, campo: str, parametros: dict) -> list[dict]:
        filas, cursor = [], None
        while True:
            consulta = dict(parametros, **({"next_cursor": cursor} if cursor else {}))
            cuerpo = self.pedir("GET", ruta, params=consulta)
            filas.extend(cuerpo.get(campo, []))
            cursor = cuerpo.get("next_cursor")
            if not cursor:
                return filas

    def imagenes(self) -> dict[str, dict]:
        return {r["public_id"]: r for r in self.paginas("resources/image/upload", "resources", {"max_results": 500})}

    def imagenes_de_carpeta(self, carpeta: str, modo: str) -> dict[str, dict]:
        if modo == "dynamic":
            filas = self.paginas("resources/by_asset_folder", "resources",
                                 {"asset_folder": carpeta, "max_results": 500})
        else:
            filas = self.paginas("resources/image/upload", "resources", {"prefix": f"{carpeta}/", "max_results": 500})
        return {r["public_id"]: r for r in filas}

    def subir_prueba(self, identificador: str) -> dict:
        subir = self._subir
        if subir is None:
            from cloudinary import uploader

            subir = uploader.upload
        try:
            return subir(IMAGEN_PRUEBA, folder=CARPETA_PRUEBA, public_id=identificador, overwrite=False,
                         cloud_name=self.nube, api_key=self.clave, api_secret=self._secreto)
        except Exception as error:  # noqa: BLE001
            raise ErrorCloudinary(f"subida rechazada ({type(error).__name__})") from None


def carpeta_de(recurso: dict, modo: str) -> str:
    if modo == "dynamic":
        return recurso.get("asset_folder") or ""
    return recurso["public_id"].rpartition("/")[0]


def en_alcance(carpeta: str) -> bool:
    return carpeta == CARPETA_PROYECTO or carpeta.startswith(CARPETA_PROYECTO + "/")


def huella(recurso: dict) -> list:
    return [recurso.get("version"), recurso.get("bytes")]


def ejecutar(root: Cuenta, nueva: Cuenta, *, confirmar, previo: dict | None = None) -> bool:
    if root.clave == nueva.clave:
        raise ErrorCloudinary("La clave Root y la nueva son la misma: revisa backend/.env.")
    modo = (root.pedir("GET", "config", params={"settings": "true"}).get("settings") or {}).get("folder_mode", "fixed")
    antes = root.imagenes()
    carpetas: dict[str, int] = {}
    for recurso in antes.values():
        nombre = carpeta_de(recurso, modo)
        carpetas[nombre] = carpetas.get(nombre, 0) + 1
    print(f"Modo de carpetas: {modo}. Imágenes vistas con Root: {len(antes)}")
    for nombre, total in sorted(carpetas.items()):
        marca = "alcance" if en_alcance(nombre) else "fuera  "
        print(f"  [{marca}] {nombre or '(raíz)'}: {total}")
    previas = (previo or {}).get("imagenes", {})
    faltantes = sorted(set(previas) - set(antes))
    if faltantes:
        raise ErrorCloudinary(f"Faltan {len(faltantes)} imágenes del inventario previo: no continuar.")

    raices = root.paginas("folders", "folders", {"max_results": 500})
    destino = next((c for c in raices if c.get("path") == CARPETA_PROYECTO), None)
    if destino is None or not destino.get("external_id"):
        raise ErrorCloudinary(f"No existe la carpeta '{CARPETA_PROYECTO}' o no tiene identificador.")
    if confirmar(f"Escribe APLICAR para dar a la clave nueva el rol Contributor en '{CARPETA_PROYECTO}': ") != "APLICAR":
        raise ErrorCloudinary("Sin confirmación: no se cambió nada.")
    root.pedir("POST", f"folder_operations/invite/{destino['external_id']}", json={
        "principal": {"id": nueva.clave, "type": "apiKey"}, "operation": "add", "roles": [ROL]})
    print("Rol de carpeta asignado.")

    esperadas = {n for n, r in antes.items() if en_alcance(carpeta_de(r, modo))}
    vistas: set[str] = set()
    try:
        vistas = set(nueva.imagenes())
    except ErrorCloudinary as error:
        print(f"Listado general con la clave nueva: {error}")
    if not esperadas <= vistas:
        for nombre in sorted(c for c in carpetas if en_alcance(c)):
            try:
                vistas |= set(nueva.imagenes_de_carpeta(nombre, modo))
            except ErrorCloudinary as error:
                print(f"Listado de '{nombre}' con la clave nueva: {error}")
    lectura = bool(esperadas) and esperadas <= vistas
    print(f"Lectura: {len(esperadas & vistas)} de {len(esperadas)} imágenes del proyecto.")

    subida, creada = False, None
    try:
        resultado = nueva.subir_prueba(f"verificacion-{uuid.uuid4().hex[:12]}")
        creada = resultado.get("public_id")
        subida = bool(creada) and creada not in antes and not resultado.get("existing")
        print(f"Subida: {'correcta' if subida else 'inesperada'} ({creada}).")
    except ErrorCloudinary as error:
        print(f"Subida: {error}")

    despues = root.imagenes()
    perdidas = [n for n, r in antes.items() if n not in despues or huella(despues[n]) != huella(r)]
    cambiadas_previas = [n for n, h in previas.items() if n in despues and huella(despues[n]) != list(h)]
    intactas = not perdidas and not cambiadas_previas
    print(f"Conservación: {len(antes) - len(perdidas)} de {len(antes)} sin cambios"
          + (f"; inventario previo: {len(previas)} comprobadas." if previas else "."))
    return lectura and subida and intactas


def main(argumentos=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--inventario", help="Inventario previo generado por verificar_cloudinary.py")
    args = parser.parse_args(argumentos)
    if not sys.stdin.isatty():
        print("Ejecútalo en una consola interactiva propia: pide la clave Root sin mostrarla.")
        return 2
    sys.path.insert(0, str(BACKEND))
    try:
        from config import Config

        nube, clave, secreto = (Config.CLOUDINARY_CLOUD_NAME, Config.CLOUDINARY_API_KEY, Config.CLOUDINARY_API_SECRET)
        if not all((nube, clave, secreto)):
            print("Faltan variables CLOUDINARY_* en la configuración local.")
            return 1
        previo = json.loads(Path(args.inventario).read_text(encoding="utf-8")) if args.inventario else None
        if previo and previo.get("nube") != nube:
            print("El inventario es de otra nube.")
            return 1
        print(f"Nube: {nube}. Introduce la clave ROOT (no se mostrará).")
        root = Cuenta(nube, getpass("API Key Root: ").strip(), getpass("API Secret Root: ").strip())
        correcto = ejecutar(root, Cuenta(nube, clave, secreto), confirmar=input, previo=previo)
    except ErrorCloudinary as error:
        print(error)
        correcto = False
    except (OSError, ValueError) as error:
        print(f"No se pudo completar ({type(error).__name__}).")
        correcto = False
    print("RESULTADO: CUMPLE. La clave Root sigue activa; desactívala solo tras actualizar todos los entornos."
          if correcto else "RESULTADO: NO CUMPLE. No desactives la clave Root.")
    return 0 if correcto else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
