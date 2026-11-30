"""Promueve un digest de ECR sobre las tareas y servicios existentes."""
import json
import os
import re
import subprocess
import sys
from time import monotonic, sleep


class DeploymentError(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise DeploymentError(message)


def aws(*args, allow_missing_scan=False):
    try:
        result = subprocess.run(
            ["aws", "--no-cli-pager", "--output", "json", *args],
            capture_output=True, text=True, check=True, timeout=60,
        )
        return json.loads(result.stdout)
    except subprocess.CalledProcessError as error:
        if allow_missing_scan and re.search(r'\(ScanNotFoundException\)', error.stderr or ''):
            return None
        raise DeploymentError(f"Falló AWS CLI: {args[0]} {args[1]}.") from None
    except (subprocess.SubprocessError, ValueError):
        raise DeploymentError(f"Falló AWS CLI: {args[0]} {args[1]}.") from None


def wait(condition, minutes, message):
    deadline = monotonic() + 60 * minutes
    while monotonic() < deadline:
        result = condition()
        if result:
            return result
        sleep(10)
    raise DeploymentError(message)


def environment(name):
    value = os.environ.get(name, "").strip()
    require(value, f"Configurar {name} en el entorno de GitHub.")
    return value


def task_template(reference, process):
    task = aws("ecs", "describe-task-definition", "--task-definition", reference, "--include", "TAGS")
    tags = task.get("tags", [])
    task = task["taskDefinition"]
    task["tags"] = [tag for tag in tags if not tag["key"].startswith("aws:")]
    containers = task["containerDefinitions"]
    require(
        task["status"] == "ACTIVE"
        and task["family"] == f"raiz-andina-{process}"
        and "FARGATE" in task.get("requiresCompatibilities", [])
        and task["networkMode"] == "awsvpc"
        and task.get("runtimePlatform") == {"cpuArchitecture": "ARM64", "operatingSystemFamily": "LINUX"}
        and len(containers) == 1 and containers[0]["name"] == process
        and containers[0].get("essential", True),
        f"La definición existente de {process} no coincide con la arquitectura de PC3.",
    )
    if process == "migration":
        require(any(
            entry["name"] == "RAIZ_AWS_RDS_HOST"
            for entry in containers[0].get("environment", [])
        ), "La definición de migración carece de la guarda del destino RDS.")
    return task


def service(cluster, name):
    response = aws("ecs", "describe-services", "--cluster", cluster, "--services", name)
    require(not response.get("failures") and len(response["services"]) == 1,
            "El servicio ECS indicado debe existir antes de desplegar.")
    item = response["services"][0]
    require(item["status"] == "ACTIVE" and item["deploymentController"]["type"] == "ECS",
            "El servicio debe estar activo y usar despliegue rolling ECS.")
    return item


def build_image(project, repository, ca_hash, sha, tag):
    repo = aws("ecr", "describe-repositories", "--repository-names", repository)["repositories"][0]
    uri = repo["repositoryUri"]
    values = {"DEPLOY_SHA": sha, "RDS_CA_SHA256": ca_hash, "ECR_URI": uri, "IMAGE_TAG": tag}
    overrides = [{"name": name, "value": value, "type": "PLAINTEXT"} for name, value in values.items()]
    started = aws(
        "codebuild", "start-build", "--project-name", project, "--source-version", sha,
        "--buildspec-override", "buildspec.yml", "--environment-variables-override", json.dumps(overrides),
    )["build"]
    build_id = started["id"]
    print(f"CodeBuild: {build_id}", flush=True)

    def completed():
        result = aws("codebuild", "batch-get-builds", "--ids", build_id)
        builds = result.get("builds", [])
        if not builds:
            return None
        build = builds[0]
        if not build["buildComplete"]:
            return None
        require(build["id"] == build_id and build["buildStatus"] == "SUCCEEDED"
                and build.get("resolvedSourceVersion") == sha,
                "CodeBuild no completó el SHA seleccionado.")
        return build

    wait(completed, 20, "CodeBuild no terminó dentro de la espera.")
    details = aws("ecr", "describe-images", "--repository-name", repository,
                  "--image-ids", f"imageTag={tag}")["imageDetails"]
    require(len(details) == 1 and tag in details[0]["imageTags"], "Etiqueta de compilación inesperada.")
    digest = details[0]["imageDigest"]
    require(re.fullmatch(r"sha256:[a-f0-9]{64}", digest), "Digest de imagen inválido.")
    return uri, digest


def check_scan(repository, digest):
    def completed():
        scan = aws("ecr", "describe-image-scan-findings", "--repository-name", repository,
                   "--image-id", f"imageDigest={digest}", "--no-paginate", allow_missing_scan=True)
        if scan is None:
            return None
        status = scan["imageScanStatus"]["status"]
        if status in {"IN_PROGRESS", "PENDING"}:
            return None
        require(status == "COMPLETE", f"Escaneo ECR no apto para promoción ({status}).")
        require(scan["imageId"]["imageDigest"] == digest, "El escaneo corresponde a otro digest.")
        require("imageScanFindings" in scan, "ECR no devolvió resultados del escaneo.")
        counts = scan["imageScanFindings"].get("findingSeverityCounts") or {}
        require(not any(counts.get(level, 0) for level in ("HIGH", "CRITICAL")),
                "ECR detectó hallazgos altos o críticos.")
        return True

    wait(completed, 5, "Escaneo básico ECR pendiente.")


def register(task, process, image):
    names = (
        "family", "taskRoleArn", "executionRoleArn", "networkMode", "containerDefinitions",
        "volumes", "placementConstraints", "requiresCompatibilities", "cpu", "memory",
        "pidMode", "ipcMode", "proxyConfiguration", "inferenceAccelerators",
        "ephemeralStorage", "runtimePlatform", "enableFaultInjection", "tags",
    )
    payload = {name: task[name] for name in names if name in task}
    container = payload["containerDefinitions"][0]
    container["image"] = image
    frontend = {name: environment(name) for name in ("FRONTEND_URL", "CORS_ORIGINS")}
    entries = container.get("environment", [])
    container["environment"] = [
        entry for entry in entries if entry["name"] not in frontend
    ] + [{"name": name, "value": value} for name, value in frontend.items()]
    if process == "migration":
        container["command"] = ["python", "-m", "scripts.migrar_aws"]
    result = aws("ecs", "register-task-definition", "--cli-input-json", json.dumps(payload))
    return result["taskDefinition"]["taskDefinitionArn"]


def migrate(cluster, definition, network):
    result = aws("ecs", "run-task", "--cluster", cluster, "--task-definition", definition,
                 "--count", "1", "--launch-type", "FARGATE", "--network-configuration", json.dumps(network))
    require(not result.get("failures") and len(result["tasks"]) == 1,
            "ECS no inició exactamente una tarea de migración.")
    arn = result["tasks"][0]["taskArn"]
    print(f"Tarea de migración: {arn}", flush=True)

    def completed():
        response = aws("ecs", "describe-tasks", "--cluster", cluster, "--tasks", arn)
        tasks = response.get("tasks", [])
        if not tasks:
            return None
        task = tasks[0]
        require(task["taskArn"] == arn and task["taskDefinitionArn"] == definition,
                "ECS devolvió otra tarea o definición de migración.")
        if task["lastStatus"] != "STOPPED":
            return None
        migration = next((container for container in task["containers"] if container["name"] == "migration"), {})
        require(migration.get("exitCode") == 0, "Alembic no confirmó una salida exitosa.")
        return True

    wait(completed, 8, "Tarea de migración sin resultado final. Revisar su ARN antes de reintentar.")


def promote(cluster, name, definition):
    aws("ecs", "update-service", "--cluster", cluster, "--service", name, "--task-definition", definition)

    def stable():
        item = service(cluster, name)
        deployments = item["deployments"]
        require(all(d.get("rolloutState") != "FAILED" for d in deployments if d["taskDefinition"] == definition),
                "ECS marcó el despliegue como fallido.")
        return (item["taskDefinition"] == definition and len(deployments) == 1
                and deployments[0]["taskDefinition"] == definition
                and deployments[0].get("rolloutState") in (None, "COMPLETED")
                and item["runningCount"] == item["desiredCount"] and item["pendingCount"] == 0)

    wait(stable, 7, "El servicio ECS no alcanzó estabilidad con el digest nuevo.")
    print(f"Servicio estable: {name}", flush=True)


def main():
    sha = environment("GITHUB_SHA")
    tag = "-".join((sha, environment("GITHUB_RUN_ID"), environment("GITHUB_RUN_ATTEMPT")))
    ca_hash = environment("AWS_RDS_CA_SHA256")
    require(re.fullmatch(r"[a-f0-9]{40}-[0-9]+-[0-9]+", tag), "Identidad de compilación inválida.")
    require(re.fullmatch(r"[a-f0-9]{64}", ca_hash), "SHA-256 de la CA de RDS inválido.")
    repository = environment("AWS_ECR_REPOSITORY")
    project = environment("AWS_CODEBUILD_PROJECT")
    cluster = environment("AWS_ECS_CLUSTER")
    services = {p: environment(f"AWS_ECS_{p.upper()}_SERVICE") for p in ("worker", "web", "scheduler")}
    migration_ref = environment("AWS_ECS_MIGRATION_TASK_DEFINITION")
    require(re.search(r":\d+$", migration_ref), "Fijar la revisión exacta de la tarea de migración.")
    network = {"awsvpcConfiguration": {"assignPublicIp": "DISABLED"}}
    for key, var, pattern in (
        ("subnets", "AWS_ECS_MIGRATION_SUBNETS", r"subnet-[a-f0-9]+"),
        ("securityGroups", "AWS_ECS_MIGRATION_SECURITY_GROUPS", r"sg-[a-f0-9]+"),
    ):
        ids = [part.strip() for part in environment(var).split(",")]
        require(all(re.fullmatch(pattern, part) for part in ids), f"Identificadores inválidos en {var}.")
        network["awsvpcConfiguration"][key] = ids

    templates = {"migration": task_template(migration_ref, "migration")}
    for process, name in services.items():
        current = service(cluster, name)
        require(current["desiredCount"] > 0 and len(current["deployments"]) == 1
                and current["runningCount"] == current["desiredCount"],
                f"El servicio {process} debe estar estable antes de promover.")
        if process == "scheduler":
            limits = current["deploymentConfiguration"]
            require(current["desiredCount"] == 1 and limits["minimumHealthyPercent"] == 0
                    and limits["maximumPercent"] == 100,
                    "El scheduler requiere una réplica y relevo sin solapamiento.")
        templates[process] = task_template(current["taskDefinition"], process)

    def ensure_no_migration():
        active = aws("ecs", "list-tasks", "--cluster", cluster, "--family", "raiz-andina-migration")
        require(not active["taskArns"], "Ya existe una tarea de migración activa.")

    ensure_no_migration()
    uri, digest = build_image(project, repository, ca_hash, sha, tag)
    check_scan(repository, digest)
    image = f"{uri}@{digest}"
    print(f"Digest aprobado en ECR: {digest}", flush=True)
    revisions = {process: register(task, process, image) for process, task in templates.items()}
    ensure_no_migration()
    migrate(cluster, revisions["migration"], network)
    for process, name in services.items():
        promote(cluster, name, revisions[process])


if __name__ == "__main__":
    try:
        main()
    except DeploymentError as exc:
        sys.exit(str(exc))
