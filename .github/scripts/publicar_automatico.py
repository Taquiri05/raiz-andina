"""Planifica y publica únicamente los componentes que difieren de producción."""
from copy import deepcopy
from hashlib import sha256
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
from promover_frontend import (
    DEPLOYMENT_ID, ORIGINS, PagesRecoveryUnverified, check_artifact, checkout_cors,
    main as publish_frontend, smoke_api,
)
from promover_raiz import (
    API, DIGEST, FRONT, STACK, Pages, REPOSITORY, SERVICES, SHA, apply_stack, command, http, pages_sha,
    push_image, repository_uri, restore_stack, revisions, run_migration, stable_services, stack_state, wait,
)
from verificar_ci_cd import main as verify_ci, verify_head
from ventana_checkout import CheckoutWindow


BACKEND_PATHS = (
    "backend/.dockerignore", "backend/Dockerfile", "backend/requirements.txt", "backend/constraints.txt",
    "backend/app", "backend/migrations", "backend/docs/openapi",
    "backend/config.py", "backend/run.py", "backend/worker.py", "backend/scheduler.py",
    "backend/scripts/monitorear_rq.py", "backend/scripts/migrar_aws.py",
)
FRONTEND_PATHS = ("frontend", ":(exclude)frontend/tests", ":(exclude)frontend/e2e",
                  ":(exclude)frontend/jest.config.cjs", ":(exclude)frontend/playwright.config.js")
ACCOUNT = "150226692307"
HISTORICAL_PAGES = "0ec9c9248c6070ec3c2ed655b12c2997759e1b6e"
CHECKOUT_CHANGE = "49166e4b55cd2c3252c1671c37b844e16412f3f8"
SCHEMA_BASE = "d4a9c1e7b3f2"
SCHEMA_HEAD = "f1e6c4a9047b"
SCHEMA_REVISION_FILE = f"backend/migrations/versions/{SCHEMA_HEAD}_checkout_idempotente.py"
SCHEMA_FINGERPRINT = "e90bfc88d5db3bdcf41ec96e6a4d44ab7497fb08573ebc158100c27a246fb7c9"


def git_check(*args):
    result = subprocess.run(["git", *args], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    require(result.returncode in (0, 1), "No se pudo comparar el historial Git.")
    return result.returncode == 0


def changed(base, sha, paths):
    require(SHA.fullmatch(base) and SHA.fullmatch(sha) and git_check("merge-base", "--is-ancestor", base, sha),
            "El SHA publicado debe ser antecesor de la revisión aprobada.")
    return not git_check("diff", "--quiet", base, sha, "--", *paths)


def changes(backend_sha, frontend_sha, sha):
    return changed(backend_sha, sha, BACKEND_PATHS), changed(frontend_sha, sha, FRONTEND_PATHS)


def migration_change(deployed, sha):
    if not changed(deployed, sha, ("backend/migrations",)):
        return False
    diff = command("git", "diff", "--name-status", "--no-renames", deployed, sha, "--", "backend/migrations",
                   stdout=subprocess.PIPE).stdout.decode().splitlines()
    content = command("git", "show", f"{sha}:{SCHEMA_REVISION_FILE}", stdout=subprocess.PIPE).stdout
    require(diff == [f"A\t{SCHEMA_REVISION_FILE}"]
            and sha256(content.replace(b"\r\n", b"\n")).hexdigest() == SCHEMA_FINGERPRINT,
            "El cambio de esquema no corresponde a la única migración aditiva admitida.")
    return True


def check_checkout_compatibility(backend_sha, frontend_sha, sha, backend, frontend, *, read_only=False):
    backend_after = sha if backend else backend_sha
    pages_after = sha if frontend else frontend_sha

    def checkout_contract(revision):
        return git_check("merge-base", "--is-ancestor", CHECKOUT_CHANGE, revision)

    requires_window = checkout_contract(backend_after) and not checkout_contract(frontend_sha)
    if requires_window:
        require(backend and frontend and frontend_sha == HISTORICAL_PAGES
                and not checkout_contract(backend_sha) and checkout_contract(pages_after)
                and (read_only or (os.environ.get("FRONTEND_AUTO") == "true"
                     and os.environ.get("RAIZ_CD_CHECKOUT_WINDOW_SHA") == sha)),
                "El frontend vigente no envía el token. La ventana requiere ambas versiones y el SHA autorizado.")
    require(not checkout_contract(pages_after) or checkout_contract(backend_after),
            "El frontend seleccionado requiere el contrato de checkout del backend nuevo.")
    return requires_window


def chatbot_task(task, parameter):
    require(re.fullmatch(rf"arn:aws:ssm:us-east-2:{ACCOUNT}:parameter/[A-Za-z0-9_./-]+", parameter),
            "Falta la referencia ARN de SSM para Groq en la cuenta y región autorizadas.")
    expected = deepcopy(task)
    container = expected["containerDefinitions"][0]
    env = container.setdefault("environment", [])
    secrets = container.setdefault("secrets", [])
    for name, value, field, items, other_items in (
        ("GROQ_MODEL", "openai/gpt-oss-20b", "value", env, secrets),
        ("CHATBOT_ENABLED", "true", "value", env, secrets),
        ("GROQ_API_KEY", parameter, "valueFrom", secrets, env),
    ):
        matches = [item for item in items if item["name"] == name]
        allowed = ("false", value) if name == "CHATBOT_ENABLED" else (value,)
        require(not any(item["name"] == name for item in other_items)
                and len(matches) <= 1 and (not matches or matches[0].get(field) in allowed),
                f"La definición web ya tiene una configuración distinta para {name}.")
        if matches:
            matches[0][field] = value
        else:
            items.append({"name": name, field: value})
    return expected


def verify_groq_parameter(parameter):
    name = "/" + parameter.split(":parameter/", 1)[1]
    response = aws("ssm", "describe-parameters", "--parameter-filters",
                   f"Key=Name,Option=Equals,Values={name}", "--no-paginate")
    parameters = response["Parameters"]
    require(len(parameters) == 1 and parameters[0]["Name"] == name
            and parameters[0]["Type"] == "SecureString", "Groq debe referenciar un SecureString existente.")


def chatbot_config_change(web, backend, frontend):
    if backend or frontend:
        return False
    target = chatbot_task(web, os.environ.get("GROQ_SSM_PARAMETER_ARN", ""))
    return target != web


def verify_chatbot_state():
    def ready():
        try:
            body, headers = http(f"{API}/api/chatbot/estado", origin=FRONT)
            return json.loads(body).get("habilitado") is True and headers.get("Access-Control-Allow-Origin") == FRONT
        except (OSError, ValueError):
            return False

    wait(ready, 2, "El estado público del chatbot no confirmó la activación y CORS.")
    record("Chatbot habilitado en el dominio oficial. Verificación GET, sin conversaciones.")


def switch_chatbot(stack, before, web, image, run, check_baseline):
    parameter = os.environ.get("GROQ_SSM_PARAMETER_ARN", "")
    verify_groq_parameter(parameter)
    target = chatbot_task(web, parameter)
    check_baseline()
    arn = register(deepcopy(target), "web", image)
    require(same_task_with_image(target, task_template(arn, "web"), image),
            "La revisión web no coincide con la configuración de activación.")
    desired = deepcopy(before)
    desired["Resources"][SERVICES["web"]]["Properties"]["TaskDefinition"] = arn
    name = f"raiz-backend-{run}"
    record(f"Activaci?n del chatbot: revisi?n web previa {revisions(before)['web'].rsplit('/', 1)[1]}.")
    executing = False

    def before_execute():
        nonlocal executing
        check_baseline()
        record("Change set validado: solo Web.TaskDefinition, sin reemplazos.")
        executing = True

    try:
        apply_stack(stack, desired, [SERVICES["web"]], name, before_execute)
        stable_services(revisions(desired))
        running_tasks(revisions(desired), image)
        verify_runtime()
        verify_chatbot_state()
        deployed, template = stack_state()
        require(template == desired and deployed["StackStatus"] == "UPDATE_COMPLETE",
                "CloudFormation no confirmó la revisión web activada.")
    except Exception:
        if executing:
            require(stack_state()[1] in (before, desired), "La pila cambió fuera de la activación.")
            restore_stack(before, desired, name, expected=(SERVICES["web"],))
            running_tasks(revisions(before), image)
            verify_runtime()
            record("Reversión de la activación confirmada.")
        else:
            try:
                aws("cloudformation", "delete-change-set", "--stack-name", STACK, "--change-set-name", name)
            except DeploymentError as cleanup:
                if "ChangeSetNotFound" not in str(cleanup):
                    raise
        raise
    record(f"Chatbot activado: ECS web {arn.rsplit('/', 1)[1]}, digest {image.split('@')[1]}. "
           "CloudFormation UPDATE_COMPLETE.")


def resolve_schema(image, run, sha, schema_diff, *, before_start, before_apply=None):
    revision = run_migration(image, "--verificar", run, before_start=before_start)
    require(revision == SCHEMA_HEAD or revision == SCHEMA_BASE and schema_diff,
            "La revisión real de RDS no es compatible con el código vigente.")
    if revision == SCHEMA_BASE:
        require(os.environ.get("RAIZ_CD_MIGRATION_SHA") == sha,
                "La escritura de checkout requiere autorización para este SHA exacto.")
        revision = run_migration(image, "--aplicar-checkout", run, before_start=before_apply or before_start)
    require(revision == SCHEMA_HEAD, "La tarea no confirmó el esquema compatible para promover o revertir ECS.")
    return revision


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
    _, stack, tasks, current_image, backend_sha = backend_state(repository_uri())
    pages_id, frontend_sha = frontend_state()
    backend, frontend = changes(backend_sha, frontend_sha, sha)
    chatbot = chatbot_config_change(tasks["web"], backend, frontend)
    current = [item.get("value") for item in tasks["web"]["containerDefinitions"][0].get("environment", [])
               if item["name"] == "CHATBOT_ENABLED"]
    if current in (["false"], ["true"], []):
        record(f"ECS web CHATBOT_ENABLED actual: {current[0] if current else 'ausente'}.")
    if chatbot:
        record("Activación del chatbot planificada con el digest web vigente.")
    readonly = os.environ["READ_ONLY"] == "true"
    record(f"Plan de CI {os.environ['CI_RUN_ID']} para Git {sha}.")
    if backend:
        schema_diff = migration_change(backend_sha, sha)
        record("Alembic: transición admitida por Git." if schema_diff else "Alembic: sin cambios en migraciones.")
        chatbot_task(tasks["web"], os.environ.get("GROQ_SSM_PARAMETER_ARN", ""))
    if check_checkout_compatibility(backend_sha, frontend_sha, sha, backend, frontend, read_only=readonly):
        record("El plan requiere una ventana de checkout para la transición histórica.")
    if frontend and os.environ.get("FRONTEND_AUTO") != "true" and not readonly:
        require(not backend, "Publicación coordinada pendiente: RAIZ_FRONTEND_CD_AUTO no está habilitada.")
        record("Pages tiene cambios; su publicación automática está desactivada.")
        frontend = False
    stable_services(revisions(stack), check_targets=False)
    running_tasks(revisions(stack), current_image)
    verify_runtime()
    smoke_api()
    record(f"Línea base ECS: Git {backend_sha}, digest {current_image.split('@')[1]}.")
    record(f"Línea base Pages: Git {frontend_sha}, despliegue {pages_id}.")
    for component, selected in (("backend", backend), ("frontend", frontend)):
        record(f"{component}: {'cambios detectados' if selected else 'sin cambios, se conserva la publicación'}.")
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as fh:
        fh.write(f"backend={str(backend and not readonly).lower()}\n")
        fh.write(f"frontend={str(frontend and not readonly).lower()}\n")
        fh.write(f"chatbot={str(chatbot and not readonly).lower()}\n")
        fh.write(f"baseline_digest={current_image.split('@')[1]}\n")
        fh.write(f"pages_id={pages_id}\n")
        fh.write(f"pages_sha={frontend_sha}\n")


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
    chatbot = os.environ.get("PROMOTE_CHATBOT") == "true"
    require(backend or frontend or chatbot, "El plan no seleccionó ningún componente.")
    require(not frontend or os.environ.get("FRONTEND_AUTO") == "true", "Pages no está habilitado en el CD.")
    verify_session("raiz-backend", run)
    expected_pages = os.environ["PAGES_ID"], os.environ["PAGES_SHA"]
    require(frontend_state() == expected_pages, "Pages cambió desde el plan.")

    uri = repository_uri()
    stack, before, templates, old_image, deployed = backend_state(uri)
    require(old_image.split("@")[1] == os.environ["BASELINE_DIGEST"]
            and (backend, frontend) == changes(deployed, expected_pages[1], sha)
            and chatbot == chatbot_config_change(templates["web"], backend, frontend),
            "El plan ya no coincide con las líneas base de producción.")
    maintenance = check_checkout_compatibility(deployed, expected_pages[1], sha, backend, frontend)
    window = CheckoutWindow(run) if maintenance else None
    if window:
        check_artifact({"sha": sha, "run_id": os.environ["GITHUB_RUN_ID"]})
    stable_services(revisions(before))
    running_tasks(revisions(before), old_image)
    smoke_api()

    def check_baseline():
        verify_head()
        require(stack_state()[1] == before, "La plantilla de ECS cambió desde el plan.")
        require(frontend_state() == expected_pages, "Pages cambió desde el plan.")

    if chatbot:
        switch_chatbot(stack, before, templates["web"], old_image, run, check_baseline)
        return

    def previous_pages():
        try:
            return frontend_state() == expected_pages
        except (ValueError, KeyError, OSError, DeploymentError):
            return False

    def verify_restored():
        require(stack_state()[1] == before and previous_pages(),
                "No se confirmaron ambas versiones previas. El checkout debe seguir cerrado.")
        stable_services(revisions(before))
        running_tasks(revisions(before), old_image)
        verify_runtime()
        smoke_api()

    image = old_image
    if backend:
        schema_diff = migration_change(deployed, sha)
        parameter = os.environ.get("GROQ_SSM_PARAMETER_ARN", "")
        proposed = {**templates, "web": chatbot_task(templates["web"], parameter)}
        verify_groq_parameter(parameter)
        image = checked_image(uri, sha, run)

    def guard_window():
        nonlocal window_closed
        check_baseline()
        if window and not window_closed:
            try:
                window.close()
            except Exception:
                record("Cierre de checkout no confirmado. Revisar si quedó una regla de esta corrida.")
                raise
            window_closed = True
        if window:
            window.check_rule()

    def promote_pair():
        nonlocal schema_confirmed
        active_template = before
        release = None
        if not backend:
            # La ausencia de cambios de backend incluye el script Alembic verificado en esta revisión.
            revision = resolve_schema(old_image, run, sha, False, before_start=check_baseline)
        else:
            check_baseline()
            revision = resolve_schema(image, run, sha, schema_diff, before_start=check_baseline,
                                      before_apply=guard_window if window else None)
            schema_confirmed = True
            if window:
                guard_window()
            desired = deepcopy(before)
            for process, task in proposed.items():
                check_baseline()
                arn = register(deepcopy(task), process, image)
                require(same_task_with_image(task, task_template(arn, process), image),
                        f"La configuración de {process} difiere de los cambios permitidos.")
                record(f"{process}: anterior {templates[process]['taskDefinitionArn'].split('/')[-1]}, "
                       f"nueva {arn.split('/')[-1]}.")
                desired["Resources"][SERVICES[process]]["Properties"]["TaskDefinition"] = arn
            check_baseline()
            if window:
                switch_backend(stack, before, templates, desired, image, run, before_switch=window.check_rule)
            else:
                switch_backend(stack, before, templates, desired, image, run)
            active_template = desired
            release = before, desired, f"raiz-backend-{run}"

        pages_id = expected_pages[0]
        try:
            stable_services(revisions(active_template))
            running_tasks(revisions(active_template), image)
            verify_runtime()
            smoke_api()
            if backend:
                verify_chatbot_state()
            if frontend:
                if window:
                    window.check_rule()
                    checkout_cors()
                pages_id = publish_frontend(expected_previous=pages_id, verify_previous=previous_pages)
        except PagesRecoveryUnverified:
            record("Pages no se pudo confirmar; ECS conserva la revisión promovida. Suspender nuevas promociones.")
            raise
        except Exception:
            if release:
                wait(previous_pages, 4, "Pages no confirma la versión previa. ECS conserva su revisión.")
                recover(*release)
                stable_services(revisions(before))
            raise

        record(f"Publicación verificada. SHA {sha}, CI {os.environ['CI_RUN_ID']}, ECR {image.split('@')[1]}, "
               f"Alembic {revision}, Pages {pages_id}.")
        for process, ref in revisions(active_template).items():
            record(f"ECS {process}: {ref.split('/')[-1]}.")

    window_closed = False
    schema_confirmed = False
    try:
        promote_pair()
    except PagesRecoveryUnverified:
        if window_closed:
            record("Pages no confirmado. La ventana continúa cerrada.")
        raise
    except Exception:
        if window_closed:
            if schema_confirmed:
                # Solo reabrir si ambas líneas base están realmente restauradas y saludables.
                verify_restored()
                window.reopen()
            else:
                record("Esquema sin confirmar. La ventana continúa cerrada.")
        raise
    if window_closed:
        try:
            window.reopen()
        except Exception:
            record("ECS y Pages verificados. Revisar el estado de la regla antes de reintentar la reapertura.")
            raise


if __name__ == "__main__":
    try:
        {"planificar": plan, "candidata": publish_candidate, "publicar": publish}[sys.argv[1]]()
    except DeploymentError as error:
        sys.exit(str(error))
    except Exception:
        sys.exit("El CD no pudo confirmar el resultado. Revisar los últimos controles registrados.")
