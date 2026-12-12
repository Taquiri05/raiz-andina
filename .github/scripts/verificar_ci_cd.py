"""Exige la corrida de CI del SHA exacto de la rama de publicación."""
import json
import os
import re
import subprocess
import sys

REPO = "Taquiri05/raiz-andina"
REF = "refs/heads/sprint3/despliegue"


def gh(path):
    result = subprocess.run(["gh", "api", path], capture_output=True, check=True, timeout=20)
    return json.loads(result.stdout)


def verify_head():
    sha = os.environ["GITHUB_SHA"]
    event = os.environ["GITHUB_EVENT_NAME"]
    authorized_dispatch = (
        event == "workflow_dispatch" and os.environ.get("RAIZ_AUTHORIZED_RELEASE_SHA") == sha
        and os.environ.get("GITHUB_WORKFLOW_REF") == f"{REPO}/.github/workflows/ci.yml@{REF}"
        and os.environ.get("GITHUB_REF_PROTECTED") == "true"
    )
    if not (
        re.fullmatch(r"[0-9a-f]{40}", sha)
        and os.environ["GITHUB_REPOSITORY"] == REPO
        and os.environ["GITHUB_REF"] == REF
        and (event == "push" or authorized_dispatch) and os.environ["GITHUB_RUN_ATTEMPT"] == "1"
        and gh(f"repos/{REPO}/git/ref/{REF.removeprefix('refs/')}")["object"]["sha"] == sha
    ):
        raise ValueError("El SHA ya no es la punta de la rama autorizada.")
    return sha


def validate_run(run, jobs, ci_id, active, sha):
    if not (
        run["id"] == int(ci_id) and run["path"] == ".github/workflows/ci.yml"
        and run["run_attempt"] == 1 and run["event"] == "push" and run["head_sha"] == sha
        and run["head_branch"] == REF.removeprefix("refs/heads/")
        and run["head_repository"]["full_name"] == REPO
        and (active and run["status"] == "in_progress"
             or (run["status"], run["conclusion"]) == ("completed", "success"))
        and [(job["status"], job["conclusion"], job["head_sha"]) for job in jobs
             if job["name"] == "CI required checks"] == [("completed", "success", sha)]
    ):
        raise ValueError("El CI requerido no aprobó esta revisión.")


def main():
    sha = verify_head()
    if "--head-only" in sys.argv:
        return
    ci_id = os.environ["CI_RUN_ID"]
    if not re.fullmatch(r"[1-9][0-9]*", ci_id):
        raise ValueError("ID de CI inválido.")
    path = f"repos/{REPO}/actions/runs/{ci_id}"
    run = gh(path)
    jobs = gh(f"{path}/attempts/{run['run_attempt']}/jobs?per_page=100")
    if jobs["total_count"] != len(jobs["jobs"]):
        raise ValueError("La lista de controles CI no está completa.")
    active = os.environ["GITHUB_EVENT_NAME"] == "push" and os.environ["GITHUB_RUN_ID"] == ci_id
    validate_run(run, jobs["jobs"], ci_id, active, sha)
    print(f"CI requerido aprobado para {sha} (corrida {ci_id}).")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit("No se verificó el CI o la punta de la rama. Publicación bloqueada.")
