"""Cierre temporal de escrituras en el listener que sirve a todas las revisiones web."""
import json
import re
from http.client import HTTPSConnection
from urllib.parse import urlsplit

from desplegar_aws import aws, require, service, wait
from promover_raiz import API, CLUSTER


# El listener normaliza el URI. Las alternativas cubren también separadores
# escapados que el servidor puede interpretar como barras.
SEP = r"(?:/|%2[fF])+"
PATHS = (
    rf"^/+api{SEP}(?:pedidos|takeaway)(?:{SEP})?$",
    rf"^/+api{SEP}pedidos{SEP}[^/]+{SEP}pagos(?:{SEP})?$",
)
PROBES = ("/api/pedidos", "/api/takeaway", "/api/pedidos/0/pagos",
          "/api/pedidos%2F0%2Fpagos", "/api/%70edidos")
TAG = "RaizCheckoutWindow"


class CheckoutWindow:
    def __init__(self, run):
        require(re.fullmatch(r"[0-9]+-1", run), "Corrida inválida para cerrar checkout.")
        self.run = run
        self.marker = f"RAIZ_CHECKOUT_MANTENIMIENTO_{run}"
        self.listener = None
        self.arn = None
        self.conditions = [
            {"Field": "http-request-method", "HttpRequestMethodConfig": {"Values": ["POST"]}},
            {"Field": "path-pattern", "PathPatternConfig": {"RegexValues": list(PATHS)}},
        ]
        self.action = {"StatusCode": "503", "ContentType": "text/plain", "MessageBody": self.marker}

    def rules(self):
        return aws("elbv2", "describe-rules", "--listener-arn", self.listener)["Rules"]

    def verify_listener(self):
        groups = service(CLUSTER, "raiz-andina-web")["loadBalancers"]
        require(len(groups) == 1, "ECS web debe tener un solo target group.")
        target = groups[0]["targetGroupArn"]
        detail = aws("elbv2", "describe-target-groups", "--target-group-arns", target)["TargetGroups"]
        require(len(detail) == 1 and len(detail[0]["LoadBalancerArns"]) == 1,
                "No se puede asegurar la cobertura de todas las tareas ECS.")
        balancer = detail[0]["LoadBalancerArns"][0]
        items = aws("elbv2", "describe-load-balancers", "--load-balancer-arns", balancer)["LoadBalancers"]
        require(len(items) == 1 and items[0]["Type"] == "application" and items[0]["Scheme"] == "internal",
                "La ventana requiere el ALB interno de la API.")
        listeners = aws("elbv2", "describe-listeners", "--load-balancer-arn", balancer)["Listeners"]
        require(len(listeners) == 1 and listeners[0]["Port"] == 80 and listeners[0]["Protocol"] == "HTTP",
                "El ALB tiene un listener adicional o incompatible.")
        self.listener = listeners[0]["ListenerArn"]
        rules = self.rules()
        forwards = {arn for rule in rules for action in rule["Actions"] if action["Type"] == "forward"
                    for arn in ([action["TargetGroupArn"]] if action.get("TargetGroupArn") else [])
                    + [item["TargetGroupArn"] for item in action.get("ForwardConfig", {}).get("TargetGroups", [])]}
        require(forwards == {target} and not any(rule.get("Transforms") for rule in rules),
                "El listener tiene otros destinos o reescrituras.")
        require(all(str(rule["Priority"]) != "1" for rule in rules),
                "La prioridad 1 está ocupada. Revisar la regla existente antes de continuar.")

    def check_rule(self):
        require(self.arn, "El ARN de la regla de checkout aún no se confirmó.")
        matches = [rule for rule in self.rules() if str(rule["Priority"]) == "1"]
        require(len(matches) == 1 and matches[0]["RuleArn"] == self.arn, "Cambió la regla de checkout.")
        rule = matches[0]
        conditions = {item["Field"]: item for item in rule["Conditions"]}
        actions = rule["Actions"]
        require(len(rule["Conditions"]) == 2 and not rule.get("Transforms")
                and conditions["http-request-method"]["HttpRequestMethodConfig"]["Values"] == ["POST"]
                and set(conditions["path-pattern"]["PathPatternConfig"]["RegexValues"]) == set(PATHS)
                and len(actions) == 1 and actions[0]["Type"] == "fixed-response"
                and actions[0]["FixedResponseConfig"] == self.action,
                "La regla del checkout difiere de la esperada.")
        records = aws("elbv2", "describe-tags", "--resource-arns", self.arn)["TagDescriptions"]
        require(len(records) == 1 and {"Key": TAG, "Value": self.run} in records[0]["Tags"],
                "La regla de checkout no pertenece a esta corrida.")

    def probes_match(self, closed):
        for path in PROBES:
            connection = HTTPSConnection(urlsplit(API).hostname, timeout=8)
            try:
                # JSON inválido e ID inexistente. Una sonda sin barrera no crea registros.
                connection.request("POST", path, body=b"{", headers={"Content-Type": "application/json"})
                response = connection.getresponse()
                blocked = response.status == 503 and response.read(512) == self.marker.encode("ascii")
                if blocked != closed or not closed and response.status not in {301, 308, 400, 401, 403, 404, 415, 422}:
                    return False
            finally:
                connection.close()
        return True

    def close(self):
        self.verify_listener()
        print(f"Cierre de checkout solicitado para {self.run}.", flush=True)
        rules = aws("elbv2", "create-rule", "--listener-arn", self.listener, "--priority", "1",
                    "--conditions", json.dumps(self.conditions), "--actions",
                    json.dumps([{"Type": "fixed-response", "FixedResponseConfig": self.action}]),
                    "--tags", json.dumps([{"Key": TAG, "Value": self.run}]))["Rules"]
        require(len(rules) == 1 and rules[0].get("RuleArn"), "No se confirmó el ARN de la ventana.")
        self.arn = rules[0]["RuleArn"]
        print(f"Regla de ventana {self.arn}.", flush=True)
        self.check_rule()
        wait(lambda: self.probes_match(True), 2, "La barrera no se confirmó desde la API pública.")

    def reopen(self):
        self.check_rule()
        aws("elbv2", "delete-rule", "--rule-arn", self.arn)
        wait(lambda: not any(rule["RuleArn"] == self.arn for rule in self.rules())
             and self.probes_match(False), 2, "La reapertura del checkout no se confirmó.")
        print("Checkout reabierto y verificado.", flush=True)
