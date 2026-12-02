"""Planifica y publica únicamente los componentes que difieren de producción."""
from copy import deepcopy
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from desplegar_aws import DeploymentError, aws, check_scan, register, require, task_template
from promover_backend_controlado import (
    record, recover, running_source, running_tasks, same_task_with_image, switch_backend, verify_runtime,
)
from promover_frontend import DEPLOYMENT_ID, ORIGINS, main as publish_frontend, smoke_api
from promover_raiz import (
    DIGEST, Pages, REPOSITORY, SERVICES, SHA, http, pages_sha, push_image, repository_uri,
    revisions, stable_services, stack_state,
)
from verificar_ci_cd import main as verify_ci, verify_head


BACKEND_PATHS = (
    "backend/.dockerignore", "backend/Dockerfile", "backend/requirements.txt", "backend/constraints.txt",
    "backend/app", "backend/migrations", "backend/docs/openapi",
    "backend/config.py", "backend/run.py", "backend/worker.py", "backend/scheduler.py",
    "backend/scripts/monitorear_rq.py", "backend/scripts/migrar_aws.py",
)
FRONTEND_PATHS = ("frontend", ":(exclude)frontend/tests", ":(exclude)frontend/e2e",
                  ":(exclude)frontend/jest.config.cjs", ":(exclude)frontend/playwright.config.js")
ACCOUNT = "150226692307"


def git_check(*args):
    result = subprocess.run(["git", *args], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    require(result.returncode in (0, 1), "No se pudo comparar el historial Git.")
    return result.returncode == 0


def changed(base, sha, paths):
    require(SHA.fullmatch(base) and SHA.fullmatch(sha) and git_check("merge-base", "--is-ancestor", base, sha),
            "El SHA publicado debe ser antecesor de la revisión aprobada.")
    return not git_check("diff", "--quiet", base, sha, "--", *paths)


def changes(backend_sha, frontend_sha, sha):
    require(not changed(backend_sha, sha, ("backend/migrations",)),
            "Hay cambios de esquema. La publicación automática requiere resolver la migración por separado.")
    return changed(backend_sha, sha, BACKEND_PATHS), changed(frontend_sha, sha, FRONTEND_PATHS)


def backend_state(uri):
    stack, template = stack_state()
    refs = revisions(template)
    tasks = {p: task_template(ref, p) for p, ref in refs.items()}
    images = {t["containerDefinitions"][0]["image"] for t in tasks.values()}
    require(len(images) == 1, "Los servicios ECS no comparten una imagen fijada.")
    image = images.pop()
    deployed = running_source(uri, image, allow_pull=False)
    return stack, template, tasks, image, deployed


def frontend_state():
    pages = Pages()
    deployed = pages.project()["canonical_deployment"]
    sha = pages_sha(deployed)
    dep_id = deployed.get("id") or ""
    require(DEPLOYMENT_ID.fullmatch(dep_id) and SHA.fullmatch(sha or "")
            and deployed.get("environment") == "production"
            and deployed.get("latest_stage", {}).get("status") == "success",
            "Pages no tiene una publicación canónica verificable.")
    markers = []
    for origin in ORIGINS:
        body, _ = http(f"{origin}/raiz-release.json?sha={sha}")
        page, headers = http(f"{origin}/?sha={sha}")
        marker = json.loads(body)
        require(marker.get("sha") == sha and b"<html" in page[:8192].lower()
                and "https://api.raiz-andina.com" in headers.get("Content-Security-Policy-Report-Only", ""),
                f"{origin} no coincide con la publicación de Pages.")
        markers.append(marker)
    require(markers[0] == markers[1], "Los orígenes sirven versiones distintas de Pages.")
    return dep_id, sha


def rollout_id():
    run = f"{os.environ['GITHUB_RUN_ID']}-{os.environ['GITHUB_RUN_ATTEMPT']}"
    require(re.fullmatch(r"[0-9]+-1", run), "Solo se admite el primer intento del push.")
    return run


def verify_session(prefix, run):
    ident = aws("sts", "get-caller-identity")
    require(ident["Arn"] == f"arn:aws:sts::{ACCOUNT}:assumed-role/raiz-andina-github-deploy/{prefix}-{run}",
            "La sesión OIDC no coincide con el rol autorizado.")


def plan():
    verify_ci()
    run = rollout_id()
    require(os.environ.get("GITHUB_REF_PROTECTED") == "true" or os.environ.get("READ_ONLY") == "true",
            "La promoción exige una rama con reglas de protección activas.")
    verify_session("raiz-plan", run)
    require(re.fullmatch(r"[a-f0-9]{64}", os.environ.get("AWS_RDS_CA_SHA256", ""))
            and re.fullmatch(r"TEST-[A-Za-z0-9-]+", os.environ.get("MP_PUBLIC_KEY", "")),
            "Falta el checksum de RDS o la clave pública Sandbox.")
    sha = verify_head()
    _, stack, _, current_image, backend_sha = backend_state(repository_uri())
    pages_id, frontend_sha = frontend_state()
    backend, frontend = changes(backend_sha, frontend_sha, sha)
    stable_services(revisions(stack), check_targets=False)
    running_tasks(revisions(stack), current_image)
    verify_runtime()
    smoke_api()
    record(f"Línea base ECS: Git {backend_sha}, digest {current_image.split('@')[1]}.")
    record(f"Línea base Pages: Git {frontend_sha}, despliegue {pages_id}.")
    for component, selected in (("backend", backend), ("frontend", frontend)):
        record(f"{component}: {'cambios detectados' if selected else 'sin cambios, se conserva la publicación'}.")
    readonly = os.environ["READ_ONLY"] == "true"
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as fh:
        fh.write(f"backend={str(backend and not readonly).lower()}\n")
        fh.write(f"frontend={str(frontend and not readonly).lower()}\n")
        fh.write(f"baseline_digest={current_image.split('@')[1]}\n")
        fh.write(f"pages_id={pages_id}\n")


def checked_image(uri, sha, run):
    tag = f"{sha}-{run}"
    images = aws("ecr", "describe-images", "--repository-name", REPOSITORY,
                 "--image-ids", f"imageTag={tag}")["imageDetails"]
    require(len(images) == 1 and tag in images[0]["imageTags"] and DIGEST.fullmatch(images[0]["imageDigest"]),
            "No se confirmó el digest ECR del SHA aprobado.")
    digest = images[0]["imageDigest"]
    check_scan(REPOSITORY, digest)
    record(f"ECR verificó {tag} y {digest} con cero hallazgos altos o críticos.")
    return f"{uri}@{digest}"


def publish_candidate():
    verify_ci()
    run = rollout_id()
    verify_session("raiz-candidate", run)
    require(os.environ.get("GITHUB_REF_PROTECTED") == "true", "La rama debe tener reglas de protección activas.")
    push_image(repository_uri(), verify_head(), run)
    verify_head()


def publish():
    verify_ci()
    run, sha = rollout_id(), verify_head()
    require(os.environ.get("GITHUB_REF_PROTECTED") == "true", "La rama debe tener reglas de protección activas.")
    backend, frontend = (os.environ[f"PROMOTE_{name}"] == "true" for name in ("BACKEND", "FRONTEND"))
    require(backend or frontend, "El plan no seleccionó ningún componente.")
    backend_release = None
    if frontend:
        pages_id, published_sha = frontend_state()
        require(pages_id == os.environ["PAGES_ID"] and changed(published_sha, sha, FRONTEND_PATHS),
                "El frontal publicado cambió desde el plan.")
    if backend:
        verify_session("raiz-backend", run)
        uri = repository_uri()
        stack, before, templates, old_image, deployed = backend_state(uri)
        require(old_image.split("@")[1] == os.environ["BASELINE_DIGEST"]
                and changed(deployed, sha, BACKEND_PATHS)
                and not changed(deployed, sha, ("backend/migrations",)),
                "El backend publicado cambió desde el plan o hay cambios de esquema.")
        stable_services(revisions(before), check_targets=False)
        image = checked_image(uri, sha, run)
        desired = deepcopy(before)
        for process, task in templates.items():
            verify_head()
            arn = register(deepcopy(task), process, image)
            require(same_task_with_image(task, task_template(arn, process), image),
                    f"La configuración de {process} cambió al registrar la revisión.")
            record(f"{process}: reversión {task['taskDefinitionArn'].split('/')[-1]}, nueva {arn.split('/')[-1]}.")
            desired["Resources"][SERVICES[process]]["Properties"]["TaskDefinition"] = arn
        switch_backend(stack, before, templates, desired, image, run)
        backend_release = before, desired, f"raiz-backend-{run}"

    if frontend:
        try:
            publish_frontend(expected_previous=pages_id)
        except Exception:
            if backend_release:
                recover(*backend_release)
            raise


if __name__ == "__main__":
    try:
        {"planificar": plan, "candidata": publish_candidate, "publicar": publish}[sys.argv[1]]()
    except DeploymentError as error:
        sys.exit(str(error))
    except Exception:
        sys.exit("El CD no pudo confirmar el resultado. Revisar los últimos controles registrados.")
