"""Lee únicamente el subject de un token obtenido del endpoint OIDC de Actions."""
import base64
import json
import os
import re
import sys
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

REPO = "Taquiri05/raiz-andina"
REF = "refs/heads/sprint3/despliegue"


def subject(token):
    _, payload, _ = token.split(".")
    claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    assert claims["iss"] == "https://token.actions.githubusercontent.com"
    assert claims["aud"] == "sts.amazonaws.com"
    assert claims["repository"] == REPO and claims["ref"] == REF and "environment" not in claims
    value = claims["sub"]
    expected = f"repo:{REPO}:ref:{REF}"
    immutable = (
        f'repo:Taquiri05@{claims.get("repository_owner_id")}/'
        f'raiz-andina@{claims.get("repository_id")}:ref:{REF}'
    )
    assert value in {expected, immutable} and re.fullmatch(r"[A-Za-z0-9_./:@-]+", value)
    return value


def main():
    url = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    endpoint = urlsplit(url)
    assert endpoint.scheme == "https" and endpoint.hostname.endswith(".actions.githubusercontent.com")
    query = urlencode({"audience": "sts.amazonaws.com"})
    request = Request(
        url + ("&" if endpoint.query else "?") + query,
        headers={"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]},
    )
    with urlopen(request, timeout=10) as response:
        value = subject(json.load(response)["value"])
    print(f"sub={value}")
    print("aud=sts.amazonaws.com")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit("No se pudo confirmar el subject OIDC. La respuesta y el token se mantienen privados.")
