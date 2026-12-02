"""Promueve exclusivamente el backend del SHA aprobado para el primer despliegue."""
from copy import deepcopy
import os
from pathlib import Path
import re
import subprocess
import sys

from desplegar_aws import DeploymentError, aws, require, task_template, wait
from promover_raiz import (
    DIGEST, REGION, REPOSITORY, SERVICES, SHA, STACK, apply_stack, command,
    push_image, repository_uri, restore_stack, retry_smoke, revisions,
    stable_services, stack_state, register,
)
from verificar_ci_cd import REPO, gh, validate_run, verify_head


RELEASE = "83b8dc0209c6aac70e0b76204e70ab6b4e4dff30"
CI_RUN = "46778450283"
KNOWN_IMAGES = {  # docs/evidencias/sprint3/actividad-3/despliegue-aws-20261129.md
    "sha256:9853a95e3e51f7d3c69fb57a711faabd306623a56727a1db314dc63f28768c7e":
        "0c6467a9e6b1381fb7e539492129985b8a94a1ac",
}
ECS_METADATA = {
    "taskDefinitionArn", "revision", "status", "requiresAttributes", "compatibilities",
    "registeredAt", "registeredBy", "deregisteredAt",
}


def record(message):
    print(message, flush=True)
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
        summary.write(f"- {message}\n")


def verify_controller_ci():
    sha = verify_head()

    def approved():
        result = gh(f"repos/{REPO}/actions/workflows/ci.yml/runs?head_sha={sha}&event=push&per_page=20")
        runs = result["workflow_runs"]
        require(len(runs) <= 1 and result["total_count"] == len(runs),
                "Hay varias corridas de CI para el workflow de despliegue.")
        if not runs or runs[0]["status"] != "completed":
            return None
        run = runs[0]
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


def running_source(uri, image):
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
    if not shas:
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
                for task in (expected, new)]
    for task in versions:
        task["tags"] = sorted(task["tags"], key=lambda tag: tag["key"])
    return versions[0] == versions[1]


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
    stable_services(current, check_targets=False)
    retry_smoke(include_pages=False)
    templates = {process: task_template(ref, process) for process, ref in current.items()}
    for process, ref in current.items():
        record(f"Reversión {process}: {ref.rsplit('/', 1)[1]}.")
    uri = repository_uri()
    verify_schema(uri, templates)

    verify_head()
    image = push_image(uri, RELEASE, run)
    record(f"ECR confirmó {image.split('@')[1]} y completó el escaneo básico con 0 hallazgos altos o críticos.")

    desired = deepcopy(before)
    for process, task in templates.items():
        arn = register(deepcopy(task), process, image)
        require(same_task_with_image(task, task_template(arn, process), image),
                f"La revisión nueva de {process} difiere en la configuración.")
        desired["Resources"][SERVICES[process]]["Properties"]["TaskDefinition"] = arn
        record(f"Nueva revisión {process}: {arn.rsplit('/', 1)[1]}.")

    executing = False
    name = f"raiz-backend-{run}"

    def before_execute():
        nonlocal executing
        verify_head()
        require(stack_state()[1] == before, "La plantilla vigente cambió durante la preparación.")
        stable_services(current, check_targets=False)
        record("Change set validado: Web, Worker y Scheduler, solo TaskDefinition y sin reemplazos.")
        executing = True

    try:
        apply_stack(stack, desired, SERVICES.values(), name, before_execute)
        stable_services(revisions(desired), check_targets=False)
        retry_smoke(include_pages=False)
        record("Web, worker y scheduler estables. Readiness, catálogo público y WebSocket verificados.")
    except Exception:
        if executing:
            recover(before, desired, name)
        else:
            aws("cloudformation", "delete-change-set", "--stack-name", STACK, "--change-set-name", name)
        raise


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--controller-ci"]:
            verify_controller_ci()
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
