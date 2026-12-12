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


def checkout_cors():
    for origin in ORIGINS:
        connection = HTTPSConnection("api.raiz-andina.com", timeout=10)
        try:
            connection.request("OPTIONS", "/api/pedidos/0/pagos", headers={
                "Origin": origin, "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type,x-seguimiento-token",
            })
            response = connection.getresponse()
            headers = {part.strip().lower() for part in
                       (response.getheader("Access-Control-Allow-Headers") or "").split(",")}
            methods = {part.strip() for part in (response.getheader("Access-Control-Allow-Methods") or "").split(",")}
            require(response.status in (200, 204) and response.getheader("Access-Control-Allow-Origin") == origin
                    and "POST" in methods and {"content-type", "x-seguimiento-token"} <= headers,
                    f"Preflight de checkout no confirmado para {origin}.")
        finally:
            connection.close()


def smoke_pages(marker, index, payment_asset, *, checkout=False):
    for origin in ORIGINS:
        cache_buster = f"?sha={marker['sha']}&run={marker['run_id']}"
        served_marker, _ = http(f"{origin}/raiz-release.json{cache_buster}")
        require(json.loads(served_marker) == marker, f"{origin} no sirve la revisión autorizada.")
        html, headers = http(f"{origin}/{cache_buster}")
        require(html == index and "https://api.raiz-andina.com" in
                headers.get("Content-Security-Policy-Report-Only", ""),
                f"HTML o cabeceras no coinciden en {origin}.")
        if checkout:
            checkout_html, checkout_headers = http(f"{origin}/checkout/pago{cache_buster}")
            require(checkout_html == index and "no-cache" in checkout_headers.get("Cache-Control", ""),
                    f"La pantalla de checkout no revalida el HTML en {origin}.")
        asset_url = quote(payment_asset.relative_to(DIST).as_posix(), safe="/")
        asset, _ = http(f"{origin}/{asset_url}")
        require(asset == payment_asset.read_bytes(), f"El bundle Sandbox no coincide en {origin}.")


def is_our_deployment(deployment, sha, message):
    return (deployment and deployment.get("environment") == "production"
            and pages_sha(deployment) == sha
            and deployment.get("deployment_trigger", {}).get("metadata", {}).get("commit_message") == message
            and deployment.get("latest_stage", {}).get("status") == "success")


class PagesRecoveryUnverified(DeploymentError):
    """El estado de Pages impide revertir con seguridad el backend."""


def publish(pages, project, previous, sha, message, check_public, verify_previous=None):
    require(pages.project()["canonical_deployment"]["id"] == previous,
            "Hubo otro despliegue de Pages durante la preparación.")
    deployment = None
    try:
        pages.publish(project["production_branch"], sha, commit_message=message)

        def confirmed():
            current = pages.project()["canonical_deployment"]
            return current if is_our_deployment(current, sha, message) else None

        deployment = wait(confirmed, 4, "Pages no confirmó esta corrida de producción.")
        wait(check_public, 4, "La revisión no pasó las comprobaciones públicas.")
    except Exception:
        try:
            active = pages.project()["canonical_deployment"]
            require(deployment is not None or is_our_deployment(active, sha, message),
                    "La carga de Pages podría seguir pendiente; debe cotejarse el ID.")
            pages.restore(previous, sha, commit_message=message)
            if verify_previous is not None:
                wait(verify_previous, 4, "Los orígenes aún no confirman el frontend anterior.")
            print(f"Pages restauró el despliegue {previous}.", flush=True)
        except Exception:
            raise PagesRecoveryUnverified(
                "Reversión de Pages sin confirmar. Mantener ECS y conciliar los despliegues."
            ) from None
        raise
    return deployment["id"]


def check_artifact(marker):
    require(json.loads((DIST / "raiz-release.json").read_bytes()) == marker,
            "El artefacto no pertenece al SHA y a la corrida autorizados.")
    index = (DIST / "index.html").read_bytes()
    payment_asset = next((path for path in (DIST / "assets").glob("*.js")
                          if re.search(rb"\bTEST-[0-9a-zA-Z]+(?:-[0-9a-zA-Z]+){2,5}\b", path.read_bytes())), None)
    require(payment_asset is not None, "El artefacto no contiene la configuración Sandbox.")
    return index, payment_asset


def main(expected_previous=None, verify_previous=None):
    verify_ci()
    sha, run_id = os.environ["GITHUB_SHA"], os.environ["GITHUB_RUN_ID"]
    marker = {"sha": sha, "run_id": run_id}
    index, payment_asset = check_artifact(marker)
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
            smoke_pages(marker, index, payment_asset, checkout=expected_previous is not None)
            smoke_api()
            if expected_previous is not None:
                checkout_cors()
            return True
        except (OSError, ValueError, DeploymentError):
            return False

    deployment = publish(pages, project, previous, sha, f"GitHub Actions {run_id}", check_public, verify_previous)
    print(f"Pages Production: Git {sha}; despliegue {deployment}; reversión {previous}.")
    print("Dos dominios verificados: revisión, bundle Sandbox, API, CORS, Engine.IO y WebSocket.")
    return deployment


if __name__ == "__main__":
    try:
        main()
    except DeploymentError as exc:
        sys.exit(str(exc))
    except Exception:
        sys.exit("La promoción del frontend no terminó. Revisar la evidencia de Pages.")
