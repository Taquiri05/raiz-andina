"""Promueve los artefactos del SHA aprobado a la pila ECS y a Pages."""
from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPRedirectHandler, Request, urlopen

from desplegar_aws import DeploymentError, aws, check_scan, environment, migrate, register, require, service, task_template, wait
from verificar_ci_cd import verify_head

REGION = "us-east-2"
STACK = "raiz-andina-pc4-services"
CLUSTER = "raiz-andina"
SERVICES = {"web": "Web", "worker": "Worker", "scheduler": "Scheduler"}
REPOSITORY = "raiz-andina/backend"
FRONT = "https://raiz-andina.com"
API = "https://api.raiz-andina.com"
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
SHA = re.compile(r"[0-9a-f]{40}")
STABLE_STACK = {"CREATE_COMPLETE", "UPDATE_COMPLETE", "UPDATE_ROLLBACK_COMPLETE"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def command(*args, timeout=90, env=None, **kwargs):
    try:
        return subprocess.run(args, check=True, stderr=subprocess.DEVNULL, timeout=timeout, env=env, **kwargs)
    except (OSError, subprocess.SubprocessError):
        raise DeploymentError(f"Falló {args[0]} durante la promoción.") from None


def http(url, *, token=None, method="GET", origin=None):
    headers = {"Accept": "application/json", "User-Agent": "raiz-andina-cd"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if origin:
        headers["Origin"] = origin
    request = Request(url, headers=headers, method=method, data=b"" if method == "POST" else None)
    open_request = build_opener(NoRedirect()).open if token else urlopen
    with open_request(request, timeout=12) as response:
        return response.read(2_000_000), response.headers


def smoke(sha=None, *, include_pages=True):
    body, _ = http(f"{API}/api/health/ready")
    require(json.loads(body).get("status") == "ok", "Readiness no confirmó el estado ok.")
    catalog, headers = http(f"{API}/api/sedes", origin=FRONT)
    require(isinstance(json.loads(catalog), list) and headers.get("Access-Control-Allow-Origin") == FRONT,
            "La API no confirmó el catálogo y CORS.")
    poll, _ = http(f"{API}/socket.io/?{urlencode({'EIO': 4, 'transport': 'polling'})}", origin=FRONT)
    require(poll.startswith(b"0{") and json.loads(poll[1:]).get("sid"), "Engine.IO no respondió al sondeo.")
    command("node", "--input-type=module", "-e", """
const ws = new WebSocket('wss://api.raiz-andina.com/socket.io/?EIO=4&transport=websocket');
const timer = setTimeout(() => process.exit(1), 10000);
ws.onmessage = ({data}) => {
  if (typeof data !== 'string' || !data.startsWith('0{')) process.exit(1);
  clearTimeout(timer);
  ws.close();
};
ws.onerror = () => process.exit(1);
""", timeout=15)
    if not include_pages:
        return
    page, _ = http(FRONT)
    require(b"<html" in page.lower(), "El dominio público no sirvió la SPA.")
    if sha:
        marker, _ = http(f"{FRONT}/raiz-release.json?sha={sha}")
        require(json.loads(marker).get("sha") == sha,
                "Pages no sirve el frontend del SHA publicado.")


def retry_smoke(sha=None, *, include_pages=True):
    def check():
        try:
            smoke(sha, include_pages=include_pages)
            return True
        except (OSError, ValueError, DeploymentError):
            return False
    wait(check, 4, "Fallaron las comprobaciones públicas.")


def pages_sha(deployment):
    return deployment.get("deployment_trigger", {}).get("metadata", {}).get("commit_hash")


class Pages:
    def __init__(self):
        account = environment("CLOUDFLARE_ACCOUNT_ID")
        self.name = environment("CLOUDFLARE_PAGES_PROJECT")
        require(re.fullmatch(r"[0-9a-f]{32}", account) and re.fullmatch(r"[a-z0-9-]+", self.name),
                "Identidad de Pages inválida.")
        self.url = f"https://api.cloudflare.com/client/v4/accounts/{account}/pages/projects/{self.name}"
        self.token = environment("CLOUDFLARE_API_TOKEN")

    def query(self, path="", method="GET"):
        try:
            body, _ = http(self.url + path, token=self.token, method=method)
            result = json.loads(body)
            require(result["success"] is True, "Cloudflare no confirmó la solicitud.")
            return result["result"]
        except (OSError, KeyError, ValueError):
            raise DeploymentError("La operación de Pages no se confirmó.") from None

    def project(self):
        result = self.query()
        require(result["name"] == self.name and result["subdomain"] == "raiz-andina-33q.pages.dev"
                and result.get("source") is None, "Pages no coincide con el Direct Upload previsto.")
        return result

    def publish(self, branch, sha, *, commit_message=None):
        require(bool(branch) and not branch.startswith("-"), "Rama de producción Pages inválida.")
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("AWS_", "ACTIONS_ID_TOKEN_")) and k != "GH_TOKEN"}
        env["WRANGLER_SEND_METRICS"] = "false"
        metadata = [f"--commit-message={commit_message}"] if commit_message else []
        command("npm", "exec", "--offline", "--yes", "--package=wrangler@4.169.1", "--",
                "wrangler", "pages", "deploy", "frontend/dist", "--project-name", self.name,
                f"--branch={branch}", f"--commit-hash={sha}", "--commit-dirty=false",
                *metadata,
                stdout=subprocess.DEVNULL, timeout=300, env=env)

    def restore(self, previous, sha, *, commit_message=None):
        current = self.project()["canonical_deployment"]
        if current["id"] == previous:
            return
        require(pages_sha(current) == sha, "Pages cambió fuera de esta corrida.")
        if commit_message:
            require(current.get("deployment_trigger", {}).get("metadata", {}).get("commit_message") == commit_message,
                    "La revisión activa pertenece a otra corrida de Pages.")
        self.query(f"/deployments/{previous}/rollback", "POST")
        wait(lambda: self.project()["canonical_deployment"]["id"] == previous, 3,
             "Pages no confirmó la reversión.")


def repository_uri():
    account = aws("sts", "get-caller-identity")["Account"]
    uri = f"{account}.dkr.ecr.{REGION}.amazonaws.com/{REPOSITORY}"
    repos = aws("ecr", "describe-repositories", "--repository-names", REPOSITORY)["repositories"]
    require(len(repos) == 1 and repos[0]["repositoryUri"] == uri, "Repositorio ECR inesperado.")
    return uri


def push_image(uri, sha, run):
    tag = f"{sha}-{run}"
    registry = uri.split("/")[0]
    password = command("aws", "ecr", "get-login-password", "--region", REGION, stdout=subprocess.PIPE).stdout
    command("docker", "login", "--username", "AWS", "--password-stdin", registry,
            input=password, stdout=subprocess.DEVNULL)
    try:
        command("docker", "tag", f"raiz-andina:{sha}", f"{uri}:{tag}")
        command("docker", "push", f"{uri}:{tag}", timeout=480)
    finally:
        command("docker", "logout", registry)
    details = aws("ecr", "describe-images", "--repository-name", REPOSITORY,
                  "--image-ids", f"imageTag={tag}")["imageDetails"]
    require(len(details) == 1 and tag in details[0]["imageTags"]
            and DIGEST.fullmatch(details[0]["imageDigest"]), "ECR no confirmó el digest esperado.")
    digest = details[0]["imageDigest"]
    check_scan(REPOSITORY, digest)
    return f"{uri}@{digest}"


def stack_state():
    stack = aws("cloudformation", "describe-stacks", "--stack-name", STACK)["Stacks"][0]
    require(stack["StackStatus"] in STABLE_STACK, "La pila de servicios no está estable.")
    body = aws("cloudformation", "get-template", "--stack-name", STACK,
               "--template-stage", "Original")["TemplateBody"]
    return stack, json.loads(body) if isinstance(body, str) else body


def validate_change_set(change_set, expected):
    require(change_set["ExecutionStatus"] == "AVAILABLE", "Conjunto de cambios no ejecutable.")
    changes = [change["ResourceChange"] for change in change_set["Changes"]]
    require(len(changes) == len(expected) and {c["LogicalResourceId"] for c in changes} == set(expected),
            "CloudFormation propone un cambio en otros recursos.")
    for change in changes:
        require((change["Action"], change["Replacement"], change["ResourceType"]) ==
                ("Modify", "False", "AWS::ECS::Service") and set(change["Scope"]) == {"Properties"},
                "CloudFormation propone un cambio distinto a una actualización del servicio.")
        targets = [detail["Target"] for detail in change["Details"]]
        require(targets and all(t["Attribute"] == "Properties" and
                (t.get("Path") == "/Properties/TaskDefinition" or
                 ("Path" not in t and t.get("Name") == "TaskDefinition"))
                for t in targets), "El cambio excede TaskDefinition.")


def apply_stack(stack, template, expected, name, before_execute=lambda: None):
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "services.json"
        path.write_text(json.dumps(template), encoding="utf-8")
        args = ["cloudformation", "create-change-set", "--stack-name", stack["StackId"],
                "--change-set-name", name, "--change-set-type", "UPDATE", "--template-body", f"file://{path}"]
        params = [{"ParameterKey": p["ParameterKey"], "UsePreviousValue": True}
                  for p in stack.get("Parameters", [])]
        if params:
            args += ["--parameters", json.dumps(params)]
        arn = aws(*args)["Id"]

    def ready():
        change = aws("cloudformation", "describe-change-set", "--change-set-name", arn, "--include-property-values")
        require(change["Status"] != "FAILED", "CloudFormation rechazó el conjunto de cambios.")
        return change if change["Status"] == "CREATE_COMPLETE" else None

    validate_change_set(wait(ready, 4, "El conjunto de cambios no está listo."), expected)
    before_execute()
    aws("cloudformation", "execute-change-set", "--change-set-name", arn)

    def finished():
        status = aws("cloudformation", "describe-stacks", "--stack-name", stack["StackId"])["Stacks"][0]["StackStatus"]
        if status.endswith("IN_PROGRESS"):
            return None
        require(status == "UPDATE_COMPLETE", "La actualización no terminó correctamente.")
        return aws("cloudformation", "describe-change-set", "--change-set-name", arn)["ExecutionStatus"] == "EXECUTE_COMPLETE"

    wait(finished, 12, "La pila no terminó la actualización.")


def revisions(template):
    result = {}
    for process, logical in SERVICES.items():
        item = template["Resources"][logical]
        value = item["Properties"]["TaskDefinition"]
        require(item["Type"] == "AWS::ECS::Service" and isinstance(value, str) and re.fullmatch(
            rf"arn:aws:ecs:{REGION}:\d{{12}}:task-definition/raiz-andina-{process}:\d+", value
        ), "La pila no fija la revisión esperada por ARN.")
        result[process] = value
    return result


def stable_services(expected, *, check_targets=True):
    def ready():
        for process, definition in expected.items():
            item = service(CLUSTER, f"raiz-andina-{process}")
            desired = item["desiredCount"]
            require(desired > 0, "Un servicio quedó sin tareas deseadas.")
            if process == "scheduler":
                limits = item["deploymentConfiguration"]
                require(desired == 1 and limits["minimumHealthyPercent"] == 0 and limits["maximumPercent"] == 100,
                        "El scheduler requiere una sola réplica y relevo sin solape.")
            if not (definition == item["taskDefinition"] and len(item["deployments"]) == 1
                    and item["deployments"][0]["taskDefinition"] == definition
                    and item["deployments"][0].get("rolloutState") == "COMPLETED"
                    and item["runningCount"] == desired and item["pendingCount"] == 0):
                return None
            if process == "web":
                groups = [lb["targetGroupArn"] for lb in item["loadBalancers"]]
                require(len(groups) == 1, "Target group web inesperado.")
                if not check_targets:
                    continue
                health = aws("elbv2", "describe-target-health", "--target-group-arn", groups[0])
                if sum(h["TargetHealth"]["State"] == "healthy" for h in health["TargetHealthDescriptions"]) != desired:
                    return None
        return True
    wait(ready, 6, "Los servicios o el target group no alcanzaron estabilidad.")


def needs_migration(current_image, uri, sha):
    prefix, _, digest = current_image.partition("@")
    require(prefix == uri and DIGEST.fullmatch(digest), "La imagen previa debe estar fijada por digest.")
    details = aws("ecr", "describe-images", "--repository-name", REPOSITORY,
                  "--image-ids", f"imageDigest={digest}")["imageDetails"]
    require(len(details) == 1 and details[0]["imageDigest"] == digest, "No se confirmó la imagen instalada.")
    candidates = {tag[:40] for tag in details[0].get("imageTags", [])
                  if re.fullmatch(r"[0-9a-f]{40}-[0-9]+-[0-9]+", tag)}
    if not candidates:
        require(environment("RAIZ_CD_LEGACY_IMAGE_DIGEST") == digest, "La línea base ECR no coincide.")
        candidates = {environment("RAIZ_CD_LEGACY_IMAGE_SHA")}
    require(len(candidates) == 1, "No se pudo identificar la revisión instalada.")
    baseline = candidates.pop()
    require(SHA.fullmatch(baseline), "SHA anterior inválido.")
    comparison = subprocess.run(["git", "diff", "--quiet", baseline, sha, "--", "backend/migrations"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    require(comparison.returncode in (0, 1), "No se pudo verificar el historial de migraciones.")
    return comparison.returncode == 1


def run_migration(image, mode, run, *, before_start):
    reference = environment("AWS_ECS_MIGRATION_TASK_DEFINITION")
    require(re.fullmatch(r"(?:arn:aws:ecs:us-east-2:\d{12}:task-definition/)?raiz-andina-migration:\d+", reference),
            "Fijar la revisión ECS de migración.")
    network = {"assignPublicIp": "ENABLED"}
    for key, variable, pattern in (
        ("subnets", "AWS_ECS_MIGRATION_SUBNETS", r"subnet-[a-f0-9]+"),
        ("securityGroups", "AWS_ECS_MIGRATION_SECURITY_GROUPS", r"sg-[a-f0-9]+"),
    ):
        network[key] = [value.strip() for value in environment(variable).split(",")]
        require(all(re.fullmatch(pattern, value) for value in network[key]), "Identificador de red inválido.")
    task = task_template(reference, "migration")
    container = task["containerDefinitions"][0]
    require(not container.get("entryPoint") and not container.get("portMappings"),
            "La tarea de Alembic debe conservar un arranque privado estándar.")
    log = container.get("logConfiguration", {})
    require(log.get("logDriver") == "awslogs" and log.get("options", {}).get("awslogs-region") == REGION
            and log["options"].get("awslogs-group") and log["options"].get("awslogs-stream-prefix"),
            "La tarea de Alembic carece de un stream verificable.")
    if mode == "--aplicar-checkout":
        host = next(item["value"] for item in container["environment"] if item["name"] == "RAIZ_AWS_RDS_HOST")
        verify_recovery_point(host)
    phase = "inspect" if mode == "--verificar" else "apply"
    before_start()
    active = aws("ecs", "list-tasks", "--cluster", CLUSTER, "--family", "raiz-andina-migration")
    require(not active["taskArns"], "Ya hay una tarea de migración en ejecución.")
    before_start()
    arn = migrate(CLUSTER, register(task, "migration", image), {"awsvpcConfiguration": network},
                  mode, f"raiz-schema-{run}-{phase}", image.partition("@")[2])
    group = log["options"]["awslogs-group"]
    stream = f"{log['options']['awslogs-stream-prefix']}/migration/{arn.rsplit('/', 1)[-1]}"

    def confirmed():
        try:
            events = aws("logs", "get-log-events", "--log-group-name", group, "--log-stream-name", stream,
                         "--start-from-head", "--limit", "100", "--no-paginate")["events"]
        except DeploymentError as error:
            if "ResourceNotFoundException" in str(error):
                return None
            raise
        markers = [event["message"].removeprefix("RAIZ_SCHEMA ") for event in events
                   if event["message"].startswith("RAIZ_SCHEMA ")]
        if not markers:
            return None
        require(len(markers) == 1 and re.fullmatch(r"[0-9a-f]{12}", markers[0]),
                "La revisión Alembic reportada es ambigua.")
        return markers[0]

    revision = wait(confirmed, 2, "CloudWatch no confirmó la revisión Alembic de la tarea.")
    print(f"Revisión Alembic verificada: {revision}.", flush=True)
    return revision


def verify_recovery_point(host):
    identifier = environment("RAIZ_CD_RDS_SNAPSHOT")
    require(re.fullmatch(r"[a-z][a-z0-9-]{0,254}", identifier), "Identificador de snapshot inválido.")
    snapshots = aws("rds", "describe-db-snapshots", "--db-snapshot-identifier", identifier)["DBSnapshots"]
    require(len(snapshots) == 1, "No se encontró un punto de recuperación inequívoco.")
    snapshot = snapshots[0]
    require(snapshot["Status"] == "available" and snapshot["SnapshotType"] == "manual"
            and snapshot["Encrypted"] and snapshot["Engine"] == "mysql"
            and snapshot["EngineVersion"].startswith("8.4."), "El snapshot no está listo para recuperar MySQL 8.4.")
    age = datetime.now(timezone.utc) - datetime.fromisoformat(snapshot["SnapshotCreateTime"])
    require(0 <= age.total_seconds() <= 86400, "El snapshot debe pertenecer a la ventana de las últimas 24 horas.")
    instances = aws("rds", "describe-db-instances", "--db-instance-identifier",
                    snapshot["DBInstanceIdentifier"])["DBInstances"]
    require(len(instances) == 1 and instances[0]["DbiResourceId"] == snapshot["DbiResourceId"]
            and instances[0]["Endpoint"]["Address"] == host
            and instances[0]["DBInstanceStatus"] == "available",
            "El snapshot no corresponde a la instancia RDS activa de la tarea.")
    print(f"Punto de recuperación RDS disponible: {identifier}.", flush=True)


def restore_stack(before, desired, name, *, check_targets=True, expected=SERVICES.values()):
    stack, current = stack_state()
    if current != before:
        require(current == desired, "La plantilla cambió fuera de esta corrida.")
        def before_execute():
            require(stack_state()[1] == desired, "La plantilla cambió antes de revertir.")
        apply_stack(stack, before, expected, f"{name}-rollback", before_execute)
    stable_services(revisions(before), check_targets=check_targets)


def current_pages(pages, sha, previous):
    current = pages.project()["canonical_deployment"]
    return current if current["id"] != previous and pages_sha(current) == sha else None


def main():
    sha = verify_head()
    run = f"{environment('GITHUB_RUN_ID')}-{environment('GITHUB_RUN_ATTEMPT')}"
    require(re.fullmatch(r"[0-9]+-[0-9]+", run), "Identidad de corrida inválida.")
    pages = Pages()
    project = pages.project()
    previous = project["canonical_deployment"]["id"]
    require(re.fullmatch(r"[a-fA-F0-9-]{36}", previous), "Pages no tiene una versión previa recuperable.")
    print(f"Referencia previa de Pages: {previous}.", flush=True)
    stack, before = stack_state()
    current = revisions(before)
    stable_services(current)
    uri = repository_uri()
    templates = {process: task_template(ref, process) for process, ref in current.items()}
    migrate_schema = needs_migration(templates["web"]["containerDefinitions"][0]["image"], uri, sha)
    require(not migrate_schema, "Los cambios de esquema requieren el CD coordinado.")
    retry_smoke()
    verify_head()
    image = push_image(uri, sha, run)
    desired = deepcopy(before)
    attempted_stack = attempted_pages = False
    name = f"raiz-{run}"
    try:
        for process, task in templates.items():
            arn = register(task, process, image)
            desired["Resources"][SERVICES[process]]["Properties"]["TaskDefinition"] = arn

        def before_execute():
            verify_head()
            require(stack_state()[1] == before, "La plantilla cambió durante la preparación.")

        attempted_stack = True
        apply_stack(stack, desired, SERVICES.values(), name, before_execute)
        stable_services(revisions(desired))
        retry_smoke()
        verify_head()
        require(pages.project()["canonical_deployment"]["id"] == previous,
                "Hubo un despliegue de Pages en paralelo.")
        attempted_pages = True
        pages.publish(project["production_branch"], sha)
        deployment = wait(lambda: current_pages(pages, sha, previous), 4, "Pages no confirmó el SHA.")
        retry_smoke(sha)
    except Exception:
        for label, attempted, recover in (
            ("Pages", attempted_pages, lambda: pages.restore(previous, sha)),
            ("ECS", attempted_stack, lambda: restore_stack(before, desired, name)),
        ):
            if attempted:
                try:
                    recover()
                    print(f"Reversión de {label} confirmada.")
                except Exception:
                    print(f"Reversión de {label} pendiente de verificación.", file=sys.stderr)
        raise
    print(f"Publicación verificada: Git {sha}, ECR {image.split('@')[1]}, Pages {deployment['id']}.")


if __name__ == "__main__":
    try:
        main()
    except DeploymentError as exc:
        sys.exit(str(exc))
    except Exception:
        sys.exit("La promoción no terminó. Revisar el estado antes de reintentar.")
