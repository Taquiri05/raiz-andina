"""Publica exclusivamente Pages y comprueba la versión desde los dos orígenes."""

import base64
import hashlib
from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import quote

from promover_raiz import API, FRONT, DeploymentError, Pages, http, pages_sha, require, wait
from verificar_ci_cd import main as verify_ci


ORIGINS = (FRONT, "https://raiz-andina-33q.pages.dev")
DIST = Path("frontend/dist")
DEPLOYMENT_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


def websocket(origin):
    key = base64.b64encode(os.urandom(16)).decode("ascii")
    expected = base64.b64encode(hashlib.sha1(
        (key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")
    ).digest()).decode("ascii")
    connection = HTTPSConnection("api.raiz-andina.com", timeout=10)
    try:
        connection.request("GET", "/socket.io/?EIO=4&transport=websocket", headers={
            "Connection": "Upgrade", "Upgrade": "websocket", "Origin": origin,
            "Sec-WebSocket-Version": "13", "Sec-WebSocket-Key": key,
        })
        response = connection.getresponse()
        require(response.status == 101 and response.getheader("Sec-WebSocket-Accept") == expected,
                f"WebSocket no confirmó el handshake para {origin}.")
    finally:
        connection.close()


def smoke_api():
    for origin in ORIGINS:
        readiness, headers = http(f"{API}/api/health/ready", origin=origin)
        require(json.loads(readiness).get("status") == "ok"
                and headers.get("Access-Control-Allow-Origin") == origin,
                f"Readiness o CORS no confirmado para {origin}.")
        catalog, _ = http(f"{API}/api/sedes", origin=origin)
        require(isinstance(json.loads(catalog), list), f"No se pudo leer el catálogo para {origin}.")
        poll, _ = http(f"{API}/socket.io/?EIO=4&transport=polling", origin=origin)
        require(poll.startswith(b"0{") and json.loads(poll[1:]).get("sid"),
                f"Engine.IO no respondió para {origin}.")
        websocket(origin)


def smoke_pages(marker, index, payment_asset):
    for origin in ORIGINS:
        cache_buster = f"?sha={marker['sha']}&run={marker['run_id']}"
        served_marker, _ = http(f"{origin}/raiz-release.json{cache_buster}")
        require(json.loads(served_marker) == marker, f"{origin} no sirve la revisión autorizada.")
        html, headers = http(f"{origin}/{cache_buster}")
        require(html == index and "https://api.raiz-andina.com" in
                headers.get("Content-Security-Policy-Report-Only", ""),
                f"HTML o cabeceras no coinciden en {origin}.")
        asset_url = quote(payment_asset.relative_to(DIST).as_posix(), safe="/")
        asset, _ = http(f"{origin}/{asset_url}")
        require(asset == payment_asset.read_bytes(), f"El bundle Sandbox no coincide en {origin}.")


def is_our_deployment(deployment, sha, message):
    return (deployment and deployment.get("environment") == "production"
            and pages_sha(deployment) == sha
            and deployment.get("deployment_trigger", {}).get("metadata", {}).get("commit_message") == message
            and deployment.get("latest_stage", {}).get("status") == "success")


def publish(pages, project, previous, sha, message, check_public):
    require(pages.project()["canonical_deployment"]["id"] == previous,
            "Hubo otro despliegue de Pages durante la preparación.")
    try:
        pages.publish(project["production_branch"], sha, commit_message=message)

        def confirmed():
            current = pages.project()["canonical_deployment"]
            return current if is_our_deployment(current, sha, message) else None

        deployment = wait(confirmed, 4, "Pages no confirmó esta corrida de producción.")
        wait(check_public, 4, "La revisión no pasó las comprobaciones públicas.")
    except Exception:
        try:
            pages.restore(previous, sha, commit_message=message)
            print(f"Pages conserva o restauró el despliegue {previous}.", flush=True)
        except Exception:
            print("Reversión de Pages pendiente de verificación.", file=sys.stderr)
        raise
    return deployment["id"]


def main(expected_previous=None):
    verify_ci()
    sha, run_id = os.environ["GITHUB_SHA"], os.environ["GITHUB_RUN_ID"]
    marker = {"sha": sha, "run_id": run_id}
    require(json.loads((DIST / "raiz-release.json").read_bytes()) == marker,
            "El artefacto no pertenece al SHA y a la corrida autorizados.")
    index = (DIST / "index.html").read_bytes()
    payment_asset = next((path for path in (DIST / "assets").glob("*.js")
                          if re.search(rb"\bTEST-[0-9a-zA-Z]+(?:-[0-9a-zA-Z]+){2,5}\b", path.read_bytes())), None)
    require(payment_asset is not None, "El artefacto no contiene la configuración Sandbox.")
    pages = Pages()
    project = pages.project()
    previous = project["canonical_deployment"]["id"]
    require(expected_previous is None or previous == expected_previous,
            "Pages cambió desde la verificación del plan.")
    require(DEPLOYMENT_ID.fullmatch(previous), "Pages no tiene un punto de reversión válido.")
    previous_deployment = pages.query(f"/deployments/{previous}")
    require(previous_deployment.get("environment") == "production"
            and previous_deployment.get("latest_stage", {}).get("status") == "success",
            "El despliegue anterior no es apto para reversión.")
    print(f"Punto de reversión de Pages: {previous}.", flush=True)
    smoke_api()
    verify_ci()

    def check_public():
        try:
            smoke_pages(marker, index, payment_asset)
            smoke_api()
            return True
        except (OSError, ValueError, DeploymentError):
            return False

    deployment = publish(pages, project, previous, sha, f"GitHub Actions {run_id}", check_public)
    print(f"Pages Production: Git {sha}; despliegue {deployment}; reversión {previous}.")
    print("Dos dominios verificados: revisión, bundle Sandbox, API, CORS, Engine.IO y WebSocket.")


if __name__ == "__main__":
    try:
        main()
    except DeploymentError as exc:
        sys.exit(str(exc))
    except Exception:
        sys.exit("La promoción del frontend no terminó. Revisar la evidencia de Pages.")
