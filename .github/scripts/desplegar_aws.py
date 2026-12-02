"""Promueve un digest de ECR sobre las tareas y servicios existentes."""
import json
import os
import re
import subprocess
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
        return json.loads(result.stdout) if result.stdout.strip() else {}
    except subprocess.CalledProcessError as error:
        if allow_missing_scan and re.search(r'\(ScanNotFoundException\)', error.stderr or ''):
            return None
        code = re.search(r"An error occurred \(([A-Za-z0-9]+)\)", error.stderr or "")
        detail = f" ({code[1]})" if code else ""
        if code and code[1] in {"AccessDenied", "AccessDeniedException", "UnauthorizedOperation", "ForbiddenException"}:
            denied = re.search(
                r"not authorized to perform:\s+([a-z][a-z0-9-]*:[A-Za-z0-9]+)"
                r"\s+on resources?:?\s+(arn:[A-Za-z0-9_./:@*+=-]+|\*)",
                error.stderr or "", re.IGNORECASE,
            )
            if denied:
                detail += f" [{denied[1]} sobre {denied[2]}]"
        raise DeploymentError(f"Falló AWS CLI: {args[0]} {args[1]}{detail}.") from None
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
