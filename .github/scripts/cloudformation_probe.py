"""Valida la plantilla vigente creando y eliminando un change set sin aplicarlo."""
import json
import os
import re
import subprocess
import sys
import time

STACK = "raiz-andina-pc4-services"
STABLE = {"CREATE_COMPLETE", "UPDATE_COMPLETE", "UPDATE_ROLLBACK_COMPLETE"}
NO_CHANGES = {
    "The submitted information didn't contain changes. Submit different information to create a change set.",
    "No updates are to be performed.",
}
NOT_FOUND = {"ChangeSetNotFound", "ChangeSetNotFoundException"}


class AwsError(RuntimeError):
    def __init__(self, operation, code):
        self.code = code
        super().__init__(f"CloudFormation {operation}: {code}.")


def aws(operation, *args):
    result = subprocess.run(
        ["aws", "cloudformation", operation, *args, "--region", "us-east-2",
         "--no-cli-pager", "--output", "json", "--cli-connect-timeout", "5",
         "--cli-read-timeout", "12"],
        capture_output=True, encoding="utf-8", timeout=25, check=False,
    )
    if result.returncode:
        code = re.search(r"An error occurred \(([A-Za-z0-9]+)\)", result.stderr)
        if code and code[1] in {"AccessDenied", "AccessDeniedException"}:
            cause = re.search(
                r"(?:no (?:identity-based|session|resource-based) policy allows"
                r"|explicit deny in (?:an? )?(?:identity-based|session|service control) policy)",
                result.stderr,
            )
            resource = re.search(r" on resource: arn:aws:cloudformation:[a-z0-9-]+:\d{12}:(stack|changeSet)\b", result.stderr)
            if cause or resource:
                print(f"Diagnóstico IAM de {operation}: "
                      f"{cause[0] if cause else 'causa no indicada'}; "
                      f"{resource[1] if resource else 'tipo de recurso no indicado'}.", flush=True)
        raise AwsError(operation, code[1] if code else f"código de salida {result.returncode}")
    return json.loads(result.stdout) if result.stdout.strip() else {}


def describe_stack():
    (stack,) = aws("describe-stacks", "--stack-name", STACK, "--no-paginate")["Stacks"]
    if stack["StackStatus"] not in STABLE:
        raise RuntimeError("La pila no está en un estado estable.")
    return stack


def validate(name, target):
    stack = describe_stack()
    template = aws("get-template", "--stack-name", stack["StackId"],
                   "--template-stage", "Original")["TemplateBody"]
    if not template or "AWS::LanguageExtensions" in json.dumps(template):
        raise RuntimeError("No se puede reutilizar la plantilla vigente con esta prueba.")
    print("Se obtuvo la plantilla original de la pila vigente.", flush=True)

    args = ["--change-set-type", "UPDATE", "--use-previous-template", "--client-token", name]
    parameters = [{"ParameterKey": p["ParameterKey"], "UsePreviousValue": True}
                  for p in stack.get("Parameters", [])]
    if parameters:
        args += ["--parameters", json.dumps(parameters)]
    if stack.get("Capabilities"):
        args += ["--capabilities", *stack["Capabilities"]]
    created = aws("create-change-set", *target, *args)
    print(f"CloudFormation aceptó la creación de {name} con la plantilla vigente.", flush=True)

    for _ in range(20):
        result = aws("describe-change-set", "--change-set-name", created["Id"], "--no-paginate")
        status = result["Status"]
        if status in {"CREATE_PENDING", "CREATE_IN_PROGRESS"}:
            time.sleep(5)
            continue
        if status == "FAILED" and result.get("StatusReason") in NO_CHANGES and not result.get("Changes"):
            print(f"CloudFormation FAILED por ausencia de cambios. {result['StatusReason']}")
            return
        reason = result.get("StatusReason") or ""
        details = " (permiso denegado)" if re.search(
            r"accessdenied|not authorized|permission", reason, re.IGNORECASE
        ) else ""
        raise RuntimeError(f"Estado {status} fuera del resultado esperado{details}.")
    raise RuntimeError("CloudFormation no llegó a un estado terminal a tiempo.")


def cleanup(name, target):
    for _ in range(4):
        try:
            aws("delete-change-set", *target)
            break
        except AwsError as error:
            if error.code in NOT_FOUND:
                break
            if error.code != "InvalidChangeSetStatus":
                raise
            time.sleep(3)
    else:
        raise RuntimeError(f"No se pudo eliminar {name}.")

    for _ in range(8):
        try:
            aws("describe-change-set", *target, "--no-paginate")
        except AwsError as error:
            if error.code not in NOT_FOUND:
                raise
            print(f"Eliminación confirmada de {name} ({error.code}).")
            return
        time.sleep(3)
    raise RuntimeError(f"No se pudo confirmar la eliminación de {name}.")


if __name__ == "__main__":
    try:
        name = os.environ["CHANGE_SET_NAME"]
        if not re.fullmatch(r"raiz-oidc-cfn-\d+-\d+", name):
            raise RuntimeError("Nombre del change set fuera del alcance de la prueba.")
        target = ["--stack-name", STACK, "--change-set-name", name]
        if sys.argv[1:] == ["--cleanup"]:
            cleanup(name, target)
        elif not sys.argv[1:]:
            validate(name, target)
        else:
            raise RuntimeError("Modo de prueba inesperado.")
    except subprocess.TimeoutExpired:
        sys.exit("La llamada a AWS agotó el tiempo de espera.")
    except RuntimeError as error:
        sys.exit(str(error))
