"""Promueve exclusivamente el backend del SHA aprobado para el primer despliegue."""
from copy import deepcopy
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from diagnosticar_rq_ecs import RqProbe, expected_identities

from desplegar_aws import DeploymentError, aws, check_scan, require, service, task_template, wait
from promover_raiz import (
    API, CLUSTER, DIGEST, REGION, REPOSITORY, SERVICES, SHA, STACK, apply_stack, command, http,
    repository_uri, restore_stack, retry_smoke, revisions,
    stable_services, stack_state,
)
from verificar_ci_cd import REPO, gh, validate_run, verify_head


RELEASE = "5316b8b8985ce8695e6b3602a66ec3fabfa82b31"
CI_RUN = "46807757811"
RELEASE_DIGEST = "sha256:9513071bbadeeade89075a0b1d9e8de875530e79085ca8d8bf756ce819a52499"
RELEASE_TAG = f"{RELEASE}-46807757971-1"
KNOWN_IMAGES = {  # docs/evidencias/sprint3/actividad-3/despliegue-aws-20261129.md
    "sha256:9853a95e3e51f7d3c69fb57a711faabd306623a56727a1db314dc63f28768c7e":
        "0c6467a9e6b1381fb7e539492129985b8a94a1ac",
}
CANDIDATE_TASKS = {
    "web": "raiz-andina-web:5",
    "worker": "raiz-andina-worker:5",
    "scheduler": "raiz-andina-scheduler:4",
}
ECS_METADATA = {
    "taskDefinitionArn", "revision", "status", "requiresAttributes", "compatibilities",
    "registeredAt", "registeredBy", "deregisteredAt",
}


def record(message):
    print(message, flush=True)
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
        summary.write(f"- {message}\n")


def run_from_required_check(sha):
    response = gh(f"repos/{REPO}/commits/{sha}/check-runs?per_page=100")
    checks = response["check_runs"]
    require(response["total_count"] == len(checks), "La lista de comprobaciones del SHA no está completa.")
    run_ids = set()
    for check in checks:
        if (check["name"] != "CI required checks" or check["head_sha"] != sha
                or (check.get("app") or {}).get("slug") != "github-actions"
                or check["status"] != "completed"):
            continue
        url = re.fullmatch(rf"https://github\.com/{re.escape(REPO)}/actions/runs/(\d+)/job/\d+",
                           check["details_url"])
        require(url is not None, "La comprobación CI no apunta a una corrida de este repositorio.")
        run_ids.add(url[1])
    require(len(run_ids) <= 1, "Hay varias corridas de CI para el workflow de despliegue.")
    return gh(f"repos/{REPO}/actions/runs/{run_ids.pop()}") if run_ids else None


def verify_controller_ci(*, from_checks=False):
    sha = verify_head()

    def approved():
        if from_checks:
            run = run_from_required_check(sha)
        else:
            result = gh(f"repos/{REPO}/actions/workflows/ci.yml/runs?head_sha={sha}&event=push&per_page=20")
            runs = result["workflow_runs"]
            require(len(runs) <= 1 and result["total_count"] == len(runs),
                    "Hay varias corridas de CI para el workflow de despliegue.")
            run = runs[0] if runs else None
        if not run or run["status"] != "completed":
            return None
        path = f"repos/{REPO}/actions/runs/{run['id']}"
        jobs = gh(f"{path}/attempts/{run['run_attempt']}/jobs?per_page=100")
        require(jobs["total_count"] == len(jobs["jobs"]), "La lista de controles CI no está completa.")
        validate_run(run, jobs["jobs"], str(run["id"]), False, sha)
        return run["id"]

    run = wait(approved, 25, "No terminó el CI del workflow de despliegue.")
    require(verify_head() == sha, "La rama se movió durante la espera del CI.")
    record(f"CI {run} aprobó el workflow de despliegue {sha}.")


def preflight():
    verify_head()
    require(os.environ["RELEASE_SHA"] == RELEASE and os.environ["RELEASE_CI"] == CI_RUN,
            "La revisión autorizada o su CI no coinciden.")
    checkout = command("git", "rev-parse", "HEAD", stdout=subprocess.PIPE).stdout.decode().strip()
    require(checkout == RELEASE, "El código fuente no coincide con el SHA autorizado.")
    path = f"repos/{REPO}/actions/runs/{CI_RUN}"
    run = gh(path)
    jobs = gh(f"{path}/attempts/{run['run_attempt']}/jobs?per_page=100")
    require(jobs["total_count"] == len(jobs["jobs"]), "La lista de controles CI no está completa.")
    validate_run(run, jobs["jobs"], CI_RUN, False, RELEASE)
    record(f"CI {CI_RUN} aprobó la revisión de la imagen {RELEASE}.")


def running_source(uri, image, *, allow_pull=True):
    prefix, _, digest = image.partition("@")
    require(prefix == uri and DIGEST.fullmatch(digest), "La imagen vigente no está fijada por digest.")
    details = aws("ecr", "describe-images", "--repository-name", REPOSITORY,
                  "--image-ids", f"imageDigest={digest}")["imageDetails"]
    require(len(details) == 1 and details[0]["imageDigest"] == digest,
            "ECR no confirmó el digest vigente.")
    shas = {tag[:40] for tag in details[0].get("imageTags", [])
            if re.fullmatch(r"[0-9a-f]{40}-[0-9]+-[0-9]+", tag)}
    if not shas and digest in KNOWN_IMAGES:
        shas.add(KNOWN_IMAGES[digest])
    if not shas and allow_pull:
        registry = uri.split("/")[0]
        password = command("aws", "ecr", "get-login-password", "--region", REGION,
                           stdout=subprocess.PIPE).stdout
        command("docker", "login", "--username", "AWS", "--password-stdin", registry,
                input=password, stdout=subprocess.DEVNULL)
        try:
            command("docker", "pull", "--platform", "linux/arm64", image,
                    stdout=subprocess.DEVNULL, timeout=240)
            result = command("docker", "image", "inspect", "--format",
                             '{{index .Config.Labels "org.opencontainers.image.revision"}}', image,
                             stdout=subprocess.PIPE)
            shas.add(result.stdout.decode().strip())
        finally:
            command("docker", "logout", registry, stdout=subprocess.DEVNULL)
    require(len(shas) == 1 and SHA.fullmatch(next(iter(shas))), "Origen Git vigente no verificable.")
    return shas.pop()


def verify_schema(uri, templates):
    for image in sorted({task["containerDefinitions"][0]["image"] for task in templates.values()}):
        baseline = running_source(uri, image)
        require(baseline != RELEASE, "El SHA autorizado ya está en al menos un servicio.")
        command("git", "merge-base", "--is-ancestor", baseline, RELEASE)
        comparison = subprocess.run(
            ["git", "diff", "--quiet", baseline, RELEASE, "--", "backend/migrations"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
        )
        require(comparison.returncode == 0,
                "Hay cambios en las migraciones o no se pudo comprobar el historial. Promoción detenida.")
        record(f"Migraciones idénticas a la imagen vigente {image.split('@')[1]} (Git {baseline}).")


def same_task_with_image(old, new, image):
    expected = deepcopy(old)
    expected["containerDefinitions"][0]["image"] = image
    # ECS genera estos metadatos al registrar una revisión.
    versions = [{key: val for key, val in task.items() if key not in ECS_METADATA}
                for task in (expected, deepcopy(new))]
    for task in versions:
        task["tags"] = sorted(task["tags"], key=lambda tag: tag["key"])
        for container in task["containerDefinitions"]:
            if "environment" not in container:
                continue
            entries = container["environment"]
            if len({entry["name"] for entry in entries}) != len(entries):
                return False
            # ECS puede devolver registros únicos de entorno en otro orden.
            container["environment"] = sorted(entries, key=lambda entry: entry["name"])
    return versions[0] == versions[1]


def running_tasks(expected, image):
    digest = image.partition("@")[2]
    tasks = {}
    for process, revision in expected.items():
        service_name = f"raiz-andina-{process}"
        current = service(CLUSTER, service_name)
        arns = aws("ecs", "list-tasks", "--cluster", CLUSTER, "--service-name", service_name,
                   "--desired-status", "RUNNING")["taskArns"]
        require(len(arns) == current["desiredCount"], f"ECS no confirmó todas las tareas de {process}.")
        result = aws("ecs", "describe-tasks", "--cluster", CLUSTER, "--tasks", *arns)
        require(not result["failures"] and len(result["tasks"]) == len(arns),
                f"ECS no devolvió todas las tareas de {process}.")
        for task in result["tasks"]:
            require(task["taskDefinitionArn"] == revision and task["lastStatus"] == "RUNNING"
                    and len(task["containers"]) == 1 and task["containers"][0]["imageDigest"] == digest,
                    f"ECS no confirmó la revisión y digest efectivos de {process}.")
        tasks[process] = result["tasks"]
        record(f"{process}: {len(arns)}/{current['desiredCount']} tareas RUNNING con el digest aprobado.")
    return tasks


def verify_runtime():
    retry_smoke(include_pages=False)
    readiness, _ = http(f"{API}/api/health/ready")
    require(json.loads(readiness).get("dependencies") == {"mysql": "ok", "redis": "ok"},
            "Readiness no confirmó RDS y Valkey.")
    record("Readiness verificó SELECT 1 en RDS y PING en Valkey. Catálogo público y WebSocket aprobados.")


def recover(before, desired, name):
    def stack_finished():
        response = aws("cloudformation", "describe-stacks", "--stack-name", STACK)
        return not response["Stacks"][0]["StackStatus"].endswith("_IN_PROGRESS")

    wait(stack_finished, 12, "La pila sigue ocupada. Reversión pendiente.")
    restore_stack(before, desired, name, check_targets=False)
    retry_smoke(include_pages=False)
    record("Reversión confirmada. Las revisiones anteriores y la API volvieron a estar estables.")


def promote():
    preflight()
    run = f"{os.environ['GITHUB_RUN_ID']}-{os.environ['GITHUB_RUN_ATTEMPT']}"
    require(re.fullmatch(r"[0-9]+-[0-9]+", run), "Identidad de la corrida inválida.")
    identity = aws("sts", "get-caller-identity")
    require(identity["Arn"] == f"arn:aws:sts::150226692307:assumed-role/raiz-andina-github-deploy/raiz-backend-{run}",
            "La sesión AWS no corresponde al rol OIDC autorizado.")
    stack, before = stack_state()
    current = revisions(before)
    require({p: ref.rsplit(':', 1)[1] for p, ref in current.items()}
            == {"web": "4", "worker": "4", "scheduler": "3"}, "Cambiaron las revisiones autorizadas para reversión.")
    stable_services(current, check_targets=False)
    retry_smoke(include_pages=False)
    templates = {process: task_template(ref, process) for process, ref in current.items()}
    for process, ref in current.items():
        record(f"Reversión {process}: {ref.rsplit('/', 1)[1]}.")
    uri = repository_uri()
    verify_schema(uri, templates)

    verify_head()
    details = aws("ecr", "describe-images", "--repository-name", REPOSITORY,
                  "--image-ids", f"imageTag={RELEASE_TAG}")["imageDetails"]
    require(len(details) == 1 and details[0]["imageDigest"] == RELEASE_DIGEST
            and RELEASE_TAG in details[0]["imageTags"], "El tag del SHA aprobado no coincide con el digest autorizado.")
    check_scan(REPOSITORY, RELEASE_DIGEST)
    image = f"{uri}@{RELEASE_DIGEST}"
    record(f"ECR verificó {RELEASE} y {RELEASE_DIGEST}, con 0 hallazgos altos o críticos.")

    desired = deepcopy(before)
    for process, task in templates.items():
        candidate = task_template(CANDIDATE_TASKS[process], process)
        require(same_task_with_image(task, candidate, image),
                f"La revisión registrada de {process} difiere en la configuración o el digest.")
        arn = candidate["taskDefinitionArn"]
        desired["Resources"][SERVICES[process]]["Properties"]["TaskDefinition"] = arn
        record(f"Revisión reutilizada {process}: {arn.rsplit('/', 1)[1]}.")

    switch_backend(stack, before, templates, desired, image, run)


def switch_backend(stack, before, templates, desired, image, run, *, before_switch=None):
    current = revisions(before)
    executing = False
    started = 0
    name = f"raiz-backend-{run}"
    final = revisions(desired)
    pre_probe = RqProbe(run, "previa", final["scheduler"], templates["scheduler"])
    post_probe = RqProbe(run, "posterior", final["scheduler"], templates["scheduler"])

    def before_execute():
        nonlocal executing, started
        verify_head()
        require(stack_state()[1] == before, "La plantilla vigente cambió durante la preparación.")
        stable_services(current, check_targets=False)
        record("Change set validado: Web, Worker y Scheduler, solo TaskDefinition y sin reemplazos.")
        completed, seconds = pre_probe.measure()
        record(f"RQ previo: heartbeat durante {seconds} s y {completed} nuevos trabajos completados. Sonda detenida.")
        verify_head()
        require(stack_state()[1] == before, "La plantilla cambió mientras se ejecutaba la sonda previa.")
        if before_switch is not None:
            before_switch()
        started = time.time()
        executing = True

    try:
        apply_stack(stack, desired, SERVICES.values(), name, before_execute)
        stable_services(final, check_targets=False)
        tasks = running_tasks(final, image)
        rq_services = {p: final[p] for p in ("worker", "scheduler")}
        require(all(len(tasks[p]) == 1 for p in rq_services), "Se requiere una tarea por servicio RQ.")
        identities = expected_identities(tasks, templates, started)
        completed, seconds = post_probe.measure(**identities)
        current_tasks = running_tasks(rq_services, image)
        for process in rq_services:
            require([task["taskArn"] for task in current_tasks[process]] == [tasks[process][0]["taskArn"]],
                    f"ECS reemplazó la tarea de {process} durante el diagnóstico posterior.")
        record(f"RQ posterior: heartbeat durante {seconds} s y {completed} nuevos trabajos completados "
               "por las tareas ECS verificadas. Sonda detenida.")
        verify_runtime()
        final_stack, final_template = stack_state()
        require(final_template == desired and final_stack["StackStatus"] == "UPDATE_COMPLETE",
                "CloudFormation no confirmó la plantilla y estado finales.")
        record("CloudFormation UPDATE_COMPLETE con la plantilla validada.")
    except Exception as error:
        if isinstance(error, DeploymentError):
            print(str(error), flush=True)
        if executing:
            recover(before, desired, name)
        else:
            try:
                aws("cloudformation", "delete-change-set", "--stack-name", STACK, "--change-set-name", name)
            except DeploymentError as cleanup:
                if "ChangeSetNotFound" not in str(cleanup):
                    raise
        raise


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--controller-ci"]:
            verify_controller_ci()
        elif sys.argv[1:] == ["--controller-ci-from-checks"]:
            verify_controller_ci(from_checks=True)
        elif sys.argv[1:] == ["--preflight"]:
            preflight()
        elif not sys.argv[1:]:
            promote()
        else:
            sys.exit("Modo de operación inesperado.")
    except DeploymentError as error:
        sys.exit(str(error))
    except Exception:
        sys.exit("La promoción se detuvo. Revisar la evidencia de la última operación confirmada.")
