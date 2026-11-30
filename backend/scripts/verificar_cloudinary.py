"""Comprueba la clave de Cloudinary y que ninguna imagen se pierda al rotarla.

    python scripts/verificar_cloudinary.py inventario <archivo.json>   # antes de rotar
    python scripts/verificar_cloudinary.py comparar <archivo.json>     # después, con la clave nueva

Usa las variables CLOUDINARY_* de la configuración local. Solo lectura: llama a `ping` y al listado de imágenes;
nunca sube, renombra ni borra. El inventario debe guardarse fuera del repositorio. No imprime credenciales.
Cubre imágenes de entrega pública (`image/upload`). Termina con 0 si todo se cumple.
"""
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
REPOSITORIO = BACKEND.parent


def listar_imagenes(listar) -> dict[str, list]:
    """{public_id: [versión, bytes]} de todas las páginas. `listar` es `cloudinary.api.resources`."""
    imagenes: dict[str, list] = {}
    cursor = None
    while True:
        opciones = {"resource_type": "image", "type": "upload", "max_results": 500}
        if cursor:
            opciones["next_cursor"] = cursor
        pagina = listar(**opciones)
        for recurso in pagina["resources"]:
            imagenes[recurso["public_id"]] = [recurso.get("version"), recurso.get("bytes")]
        cursor = pagina.get("next_cursor")
        if not cursor:
            return imagenes


def comparar(antes: dict, despues: dict) -> dict[str, list[str]]:
    """Diferencias que importan: lo que desapareció o cambió. Lo nuevo solo se informa."""
    return {
        "faltan": sorted(set(antes) - set(despues)),
        "cambiaron": sorted(k for k in set(antes) & set(despues) if list(antes[k]) != list(despues[k])),
        "nuevas": sorted(set(despues) - set(antes)),
    }


def ruta_fuera_del_repositorio(archivo: str) -> Path:
    ruta = Path(archivo).resolve()
    if ruta.is_relative_to(REPOSITORIO):
        raise ValueError("Guarda el inventario fuera del repositorio.")
    return ruta


def main(argumentos, *, cliente=None, nube=None) -> int:
    if len(argumentos) != 2 or argumentos[0] not in ("inventario", "comparar"):
        print(__doc__)
        return 2
    accion = argumentos[0]
    try:
        archivo = ruta_fuera_del_repositorio(argumentos[1])
        if accion == "inventario" and archivo.exists():
            raise ValueError("El archivo ya existe: usa un nombre nuevo para no perder el inventario anterior.")
        previo = json.loads(archivo.read_text(encoding="utf-8")) if accion == "comparar" else None
    except (ValueError, OSError) as error:
        print(error if isinstance(error, ValueError) else "No se pudo leer el inventario.")
        return 2

    try:
        if cliente is None:
            sys.path.insert(0, str(BACKEND))
            import cloudinary
            import cloudinary.api

            from config import Config

            if not all((Config.CLOUDINARY_CLOUD_NAME, Config.CLOUDINARY_API_KEY, Config.CLOUDINARY_API_SECRET)):
                print("Faltan variables CLOUDINARY_* en la configuración local.")
                return 1
            cloudinary.config(cloud_name=Config.CLOUDINARY_CLOUD_NAME, api_key=Config.CLOUDINARY_API_KEY,
                              api_secret=Config.CLOUDINARY_API_SECRET, secure=True)
            cliente, nube = cloudinary.api, Config.CLOUDINARY_CLOUD_NAME
        cliente.ping()
        actuales = listar_imagenes(cliente.resources)
    except Exception as error:  # noqa: BLE001 - el mensaje del proveedor podría incluir la clave
        print(f"Cloudinary rechazó o no completó la consulta ({type(error).__name__}).")
        return 1

    print(f"Clave aceptada. Nube: {nube}. Imágenes: {len(actuales)}")
    if accion == "inventario":
        if not actuales:
            print("RESULTADO: NO CUMPLE (inventario vacío)")
            return 1
        archivo.write_text(json.dumps({"nube": nube, "imagenes": actuales}, indent=1), encoding="utf-8")
        print("RESULTADO: CUMPLE (inventario guardado)")
        return 0

    diferencias = comparar(previo["imagenes"], actuales)
    misma_nube = previo["nube"] == nube
    print(f"Misma nube: {'sí' if misma_nube else 'NO'} | antes: {len(previo['imagenes'])} | "
          f"faltan: {len(diferencias['faltan'])} | cambiaron: {len(diferencias['cambiaron'])} | "
          f"nuevas: {len(diferencias['nuevas'])}")
    for nombre in diferencias["faltan"][:20] + diferencias["cambiaron"][:20]:
        print(f"  revisar: {nombre}")
    correcto = misma_nube and not diferencias["faltan"] and not diferencias["cambiaron"]
    print("RESULTADO: CUMPLE" if correcto else "RESULTADO: NO CUMPLE")
    return 0 if correcto else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
