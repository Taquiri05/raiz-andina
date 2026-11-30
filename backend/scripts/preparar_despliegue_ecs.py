"""Genera los archivos del siguiente despliegue en ECS sin escribir en AWS.

    python scripts/preparar_despliegue_ecs.py revisiones --digest sha256:... --salida <carpeta>
        [--origen https://dominio ...] [--limite-login "20 per minute"] [--ip-cliente-cloudfront]
        [--cloudinary] [--mercadopago --mp-rotado]
    python scripts/preparar_despliegue_ecs.py plantilla --web <ARN> --worker <ARN> --scheduler <ARN> --salida <carpeta>

`revisiones` parte de las definiciones que usan hoy los servicios y escribe un JSON por servicio, listo para
`aws ecs register-task-definition`. `plantilla` copia la plantilla de la pila de servicios cambiando solo los tres
ARN, y guarda la actual para revertir. Solo ejecuta consultas (lista cerrada). Los archivos contienen
identificadores de la cuenta, nunca valores secretos: la carpeta debe estar fuera del repositorio.
"""
import argparse
import copy
import json
import re
import subprocess
import sys
from pathlib import Path

REPOSITORIO_LOCAL = Path(__file__).resolve().parents[2]
CLUSTER = "raiz-andina"
PILA = "raiz-andina-pc4-services"
ALB = "raiz-andina-pc4-internal"
REPOSITORIO_ECR = "raiz-andina/backend"
SERVICIOS = ("web", "worker", "scheduler")
RECURSOS = {"web": "Web", "worker": "Worker", "scheduler": "Scheduler"}
RAIZ_PARAMETROS = "/raiz-andina/runtime"
CONSULTAS = frozenset({
    ("ecs", "describe-services"), ("ecs", "describe-task-definition"), ("ecr", "describe-images"),
    ("ssm", "describe-parameters"), ("cloudformation", "get-template"),
    ("elbv2", "describe-load-balancers"), ("ec2", "describe-subnets"),
})
CAMPOS = (
    "family", "taskRoleArn", "executionRoleArn", "networkMode", "containerDefinitions", "volumes",
    "placementConstraints", "requiresCompatibilities", "cpu", "memory", "pidMode", "ipcMode",
    "proxyConfiguration", "inferenceAccelerators", "ephemeralStorage", "runtimePlatform", "enableFaultInjection",
)
CLOUDINARY = ("CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET")
# El worker concilia cada 2 min desde el minuto 5: 15 intentos cubren los 30 min en que vence un pedido sin pago.
INTENTOS_CONCILIACION = "15"


class PreparacionError(RuntimeError):
    pass


def exigir(condicion, mensaje):
    if not condicion:
        raise PreparacionError(mensaje)


def crear_cliente(perfil: str, region: str):
    def consultar(*argumentos):
        exigir(argumentos[:2] in CONSULTAS, "Este script solo ejecuta consultas.")
        resultado = subprocess.run(
            ["aws", *argumentos, "--profile", perfil, "--region", region, "--output", "json", "--no-cli-pager"],
            capture_output=True, text=True, encoding="utf-8", timeout=60,
        )
        exigir(resultado.returncode == 0, f"Falló la consulta AWS {argumentos[0]} {argumentos[1]}.")
        return json.loads(resultado.stdout)

    return consultar


def secretos_requeridos(cloudinary: bool, mercadopago: bool) -> dict[str, list[str]]:
    """Variables que recibe cada servicio desde SSM. Nunca MP_WEBHOOK_SECRET: el webhook sigue desactivado."""
    requeridos = {servicio: [] for servicio in SERVICIOS}
    if mercadopago:
        requeridos["web"].append("MP_ACCESS_TOKEN")
        requeridos["worker"].append("MP_ACCESS_TOKEN")
    if cloudinary:
        requeridos["web"].extend(CLOUDINARY)
    return requeridos


def redes_del_alb(consultar) -> str:
    """CIDR de las subredes del ALB interno: el único par que entrega solicitudes a web."""
    balanceadores = consultar("elbv2", "describe-load-balancers", "--names", ALB)["LoadBalancers"]
    exigir(len(balanceadores) == 1 and balanceadores[0]["Scheme"] == "internal", "El ALB debe ser interno.")
    subredes = [zona["SubnetId"] for zona in balanceadores[0]["AvailabilityZones"]]
    bloques = consultar("ec2", "describe-subnets", "--subnet-ids", *subredes)["Subnets"]
    exigir(len(bloques) == len(subredes) > 0, "No se identificaron las subredes del ALB.")
    return ",".join(sorted(bloque["CidrBlock"] for bloque in bloques))


def nueva_revision(actual: dict, servicio: str, imagen: str, secretos: dict[str, str], origenes: list[str] | None,
                   redes_alb: str | None = None, limite_login: str | None = None) -> dict:
    """Copia la definición vigente cambiando solo imagen, variables previstas y referencias nuevas."""
    payload = {campo: copy.deepcopy(actual[campo]) for campo in CAMPOS if campo in actual}
    contenedores = payload["containerDefinitions"]
    exigir(len(contenedores) == 1 and contenedores[0]["name"] == servicio
           and payload["family"] == f"raiz-andina-{servicio}", f"Definición inesperada para {servicio}.")
    contenedor = contenedores[0]
    contenedor["image"] = imagen
    variables = {v["name"]: v["value"] for v in contenedor.get("environment", [])}
    exigir("CLOUDINARY_ELIMINACION_REMOTA" not in variables, "El borrado remoto de imágenes debe seguir apagado.")
    exigir(variables.get("MAIL_BACKEND") == "archivo", "MAIL_BACKEND debe seguir en archivo.")
    if origenes:
        # El primero es el frontend de los enlaces; todos se admiten en CORS y Socket.IO.
        variables.update(FRONTEND_URL=origenes[0], CORS_ORIGINS=",".join(origenes))
    if servicio == "web" and limite_login:
        variables["RATELIMIT_LOGIN"] = limite_login
    if servicio == "web" and redes_alb:
        variables["TRUSTED_PROXY_CIDRS"] = redes_alb
    if servicio == "worker":
        variables["PAGOS_CONCILIACION_MAX_INTENTOS"] = INTENTOS_CONCILIACION
    contenedor["environment"] = [{"name": n, "value": v} for n, v in variables.items()]
    referencias = {s["name"]: s["valueFrom"] for s in contenedor.get("secrets", [])}
    referencias.update(secretos)
    exigir("MP_WEBHOOK_SECRET" not in referencias, "El webhook sigue desactivado.")
    contenedor["secrets"] = [{"name": n, "valueFrom": v} for n, v in referencias.items()]
    return payload


def cambiar_plantilla(plantilla: dict, arns: dict[str, str]) -> dict:
    """Sustituye únicamente TaskDefinition en los tres servicios."""
    nueva = copy.deepcopy(plantilla)
    for servicio, logico in RECURSOS.items():
        recurso = nueva["Resources"].get(logico, {})
        exigir(recurso.get("Type") == "AWS::ECS::Service", f"La pila no tiene el servicio {logico}.")
        arn = arns[servicio]
        exigir(re.fullmatch(rf"arn:aws:ecs:[a-z0-9-]+:\d{{12}}:task-definition/raiz-andina-{servicio}:\d+", arn),
               f"ARN de revisión inválido para {servicio}.")
        recurso["Properties"]["TaskDefinition"] = arn
    return nueva


def carpeta_de_salida(ruta: str) -> Path:
    carpeta = Path(ruta).resolve()
    exigir(not carpeta.is_relative_to(REPOSITORIO_LOCAL), "La carpeta de salida debe estar fuera del repositorio.")
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


def _escribir(carpeta: Path, nombre: str, datos: dict) -> None:
    (carpeta / nombre).write_text(json.dumps(datos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Escrito: {carpeta / nombre}")


def preparar_revisiones(consultar, args) -> None:
    exigir(re.fullmatch(r"sha256:[a-f0-9]{64}", args.digest), "Digest inválido.")
    exigir(not args.mercadopago or args.mp_rotado,
           "Mercado Pago no se incluye hasta resolver la rotación (--mp-rotado la declara resuelta).")
    exigir(all(re.fullmatch(r"https://[a-z0-9.-]+\.[a-z]{2,}", o) for o in args.origen or ()),
           "Cada origen debe ser https://host, sin barra final ni ruta.")
    exigir(not args.limite_login or re.fullmatch(r"(?:[1-9]|[1-5]\d|60) per minute", args.limite_login),
           "El límite de login debe ser 'N per minute', con N entre 1 y 60.")
    imagenes = consultar("ecr", "describe-images", "--repository-name", REPOSITORIO_ECR,
                         "--image-ids", f"imageDigest={args.digest}")["imageDetails"]
    exigir(len(imagenes) == 1, "El digest no está en ECR.")
    existentes = {p["Name"] for p in consultar(
        "ssm", "describe-parameters", "--parameter-filters",
        f"Key=Name,Option=BeginsWith,Values={RAIZ_PARAMETROS}/")["Parameters"]}
    requeridos = secretos_requeridos(args.cloudinary, args.mercadopago)
    faltan = [f"{RAIZ_PARAMETROS}/{s}/{n}" for s, nombres in requeridos.items() for n in nombres
              if f"{RAIZ_PARAMETROS}/{s}/{n}" not in existentes]
    exigir(not faltan, "Faltan parámetros en SSM: " + ", ".join(faltan))

    descritos = consultar("ecs", "describe-services", "--cluster", CLUSTER, "--services",
                          *(f"raiz-andina-{s}" for s in SERVICIOS))
    exigir(not descritos.get("failures") and len(descritos["services"]) == 3, "No se encontraron los tres servicios.")
    actuales = {s["serviceName"]: s["taskDefinition"] for s in descritos["services"]}
    redes_alb = redes_del_alb(consultar) if args.ip_cliente_cloudfront else None
    carpeta = carpeta_de_salida(args.salida)
    for servicio in SERVICIOS:
        referencia = actuales[f"raiz-andina-{servicio}"]
        definicion = consultar("ecs", "describe-task-definition", "--task-definition", referencia)["taskDefinition"]
        contenedor = definicion["containerDefinitions"][0]
        repositorio = contenedor["image"].split("@")[0]
        cuenta = referencia.split(":")[4]
        region = referencia.split(":")[3]
        secretos = {n: f"arn:aws:ssm:{region}:{cuenta}:parameter{RAIZ_PARAMETROS}/{servicio}/{n}"
                    for n in requeridos[servicio]}
        payload = nueva_revision(definicion, servicio, f"{repositorio}@{args.digest}", secretos, args.origen, redes_alb, args.limite_login)
        previas = {v["name"]: v["value"] for v in contenedor.get("environment", [])}
        cambios = [v["name"] for v in payload["containerDefinitions"][0]["environment"]
                   if previas.get(v["name"]) != v["value"]]
        print(f"{servicio} (desde {referencia.rsplit('/', 1)[-1]}): variables {cambios or 'sin cambios'}; "
              f"secretos nuevos {sorted(secretos) or 'ninguno'}")
        _escribir(carpeta, f"{servicio}.json", payload)


def preparar_plantilla(consultar, args) -> None:
    cuerpo = consultar("cloudformation", "get-template", "--stack-name", PILA)["TemplateBody"]
    exigir(isinstance(cuerpo, dict), "La plantilla no es JSON: revísala a mano.")
    nueva = cambiar_plantilla(cuerpo, {s: getattr(args, s) for s in SERVICIOS})
    carpeta = carpeta_de_salida(args.salida)
    _escribir(carpeta, "plantilla-anterior.json", cuerpo)
    _escribir(carpeta, "plantilla-nueva.json", nueva)


def main(argumentos=None, *, consultar=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--perfil", default="raiz-andina")
    parser.add_argument("--region", default="us-east-2")
    acciones = parser.add_subparsers(dest="accion", required=True)
    revisiones = acciones.add_parser("revisiones")
    revisiones.add_argument("--digest", required=True)
    revisiones.add_argument("--origen", action="append", help="Repetible; el primero será FRONTEND_URL.")
    revisiones.add_argument("--limite-login")
    revisiones.add_argument("--ip-cliente-cloudfront", action="store_true",
                            help="Confía en CF-Connecting-IP desde el ALB. Exige la función de CloudFront que la sobrescribe.")
    revisiones.add_argument("--cloudinary", action="store_true")
    revisiones.add_argument("--mercadopago", action="store_true")
    revisiones.add_argument("--mp-rotado", action="store_true")
    plantilla = acciones.add_parser("plantilla")
    for servicio in SERVICIOS:
        plantilla.add_argument(f"--{servicio}", required=True)
    for accion in (revisiones, plantilla):
        accion.add_argument("--salida", required=True)
    args = parser.parse_args(argumentos)
    try:
        consultar = consultar or crear_cliente(args.perfil, args.region)
        (preparar_revisiones if args.accion == "revisiones" else preparar_plantilla)(consultar, args)
    except PreparacionError as error:
        print(error)
        return 1
    print("Sin cambios en AWS.")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
