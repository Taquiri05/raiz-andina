"""Ejecuta cada sonda de lectura RQ y vincula sus muestras con ECS."""
from datetime import datetime
import re
import json
from pathlib import Path
import time

from desplegar_aws import DeploymentError, aws, require, service, wait
from promover_raiz import CLUSTER


class RqProbe:
    def __init__(self, run, phase, revision, template):
        self.phase = phase
        self.run = f"raiz-rq-{run}-{phase}"
        self.revision = revision
        container = template["containerDefinitions"][0]
        require(not container.get("portMappings"), "El contenedor de diagnóstico no debe publicar puertos.")
        self.container = container["name"]
        entry = container.get("entryPoint")
        require(not entry or entry == ["python"], "Punto de entrada del diagnóstico no previsto.")
        self.python = [] if entry else ["python"]
        logs = container.get("logConfiguration", {})
        require(logs.get("logDriver") == "awslogs", "El scheduler no tiene salida CloudWatch.")
        self.group = logs["options"]["awslogs-group"]
        self.prefix = logs["options"]["awslogs-stream-prefix"]
        self.arn = None
        self.attempted = False
        self.deadline = 0

    def start(self):
        scheduler = service(CLUSTER, "raiz-andina-scheduler")
        net = scheduler.get("networkConfiguration") or {}
        vpc = net.get("awsvpcConfiguration") or {}
        require(vpc.get("subnets") and vpc.get("securityGroups")
                and vpc.get("assignPublicIp") in {"DISABLED", "ENABLED"},
                "La red awsvpc vigente del scheduler está incompleta.")
        require(not scheduler.get("loadBalancers") and not scheduler.get("serviceRegistries")
                and not any((deployment.get("serviceConnectConfiguration") or {}).get("enabled")
                            for deployment in scheduler.get("deployments", [])),
                "El scheduler tiene publicación de red y no puede prestar su configuración al diagnóstico.")
        # Usa la red existente, incluida la asignación de IP necesaria para el arranque de Fargate.
        print(f"Red RQ heredada del scheduler: {len(vpc['subnets'])} subredes, "
              f"{len(vpc['securityGroups'])} grupos, assignPublicIp={vpc['assignPublicIp']}.", flush=True)
        script = Path(__file__).with_name("leer_rq_valkey.py").read_text(encoding="utf-8")
        self.started = int(time.time())
        self.deadline = self.started + 270
        overrides = {"containerOverrides": [{
            "name": self.container,
            "command": [*self.python, "-c", script, str(self.deadline)],
        }]}
        args = ["--launch-type", "FARGATE"]
        if scheduler.get("capacityProviderStrategy"):
            require(all(p["capacityProvider"] == "FARGATE" for p in scheduler["capacityProviderStrategy"]),
                    "El proveedor de capacidad del scheduler no coincide con el diagnóstico.")
            args = ["--capacity-provider-strategy", json.dumps(scheduler["capacityProviderStrategy"])]
        self.attempted = True
        result = aws("ecs", "run-task", "--cluster", CLUSTER, "--count", "1", *args,
                     "--platform-version", scheduler["platformVersion"],
                     "--task-definition", self.revision, "--started-by", self.run,
                     "--client-token", self.run, "--network-configuration", json.dumps(net),
                     "--overrides", json.dumps(overrides),
                     "--disable-execute-command", "--tags", "key=RaizDiagnostico,value=rq")
        tasks = result["tasks"]
        if len(tasks) == 1:
            self.arn = tasks[0]["taskArn"]
        require(self.arn is not None and not result["failures"], "ECS no inició el diagnóstico autorizado.")
        print(f"Tarea RQ {self.phase} {self.arn.rsplit('/', 1)[-1]}.", flush=True)

    def samples(self):
        task = aws("ecs", "describe-tasks", "--cluster", CLUSTER, "--tasks", self.arn)["tasks"]
        require(not task or task[0]["lastStatus"] != "STOPPED", "La tarea RQ terminó antes de completar la evidencia.")
        stream = f"{self.prefix}/{self.container}/{self.arn.rsplit('/', 1)[-1]}"
        try:
            logs = aws("logs", "get-log-events", "--log-group-name", self.group, "--log-stream-name", stream,
                       "--start-time", str(self.started * 1000), "--limit", "100", "--no-paginate")["events"]
        except DeploymentError as error:
            if "ResourceNotFoundException" in str(error):
                return []
            raise
        result = []
        for event in logs:
            message = event["message"]
            require(not message.startswith("RUNTIME_RQ_ERROR "), "La tarea no completó sus consultas de solo lectura.")
            if message.startswith("RUNTIME_RQ "):
                result.append(json.loads(message.removeprefix("RUNTIME_RQ ")))
        return result

    def measure(self, **expected):
        try:
            self.start()
            while time.time() < self.deadline:
                result = successful_pair(self.samples(), **expected)
                if result:
                    return result
                time.sleep(5)
            raise DeploymentError(f"RQ {self.phase}: expiró la ventana para confirmar heartbeat y actividad.")
        finally:
            self.stop()

    def stop(self):
        if not self.attempted:
            return
        tasks = [self.arn] if self.arn else aws("ecs", "list-tasks", "--cluster", CLUSTER,
                                               "--started-by", self.run)["taskArns"]
        require(len(tasks) <= 1, "La identificación de la tarea de diagnóstico es ambigua.")
        if not tasks:
            return
        task = aws("ecs", "describe-tasks", "--cluster", CLUSTER, "--tasks", *tasks)["tasks"]
        if not task or task[0]["lastStatus"] != "STOPPED":
            aws("ecs", "stop-task", "--cluster", CLUSTER, "--task", tasks[0],
                "--reason", "Fin del diagnóstico autorizado de RQ")
        def stopped():
            tasks_now = aws("ecs", "describe-tasks", "--cluster", CLUSTER, "--tasks", *tasks)["tasks"]
            return len(tasks_now) == 1 and tasks_now[0]["lastStatus"] == "STOPPED"

        wait(stopped, 2, f"No se confirmó la detención de la tarea RQ {self.phase}.")
        print(f"Tarea RQ {self.phase} {tasks[0].rsplit('/', 1)[-1]} confirmada STOPPED.", flush=True)


def startup_events(task, template):
    container = template["containerDefinitions"][0]
    log = container["logConfiguration"]
    require(log["logDriver"] == "awslogs", "Falta el stream CloudWatch del servicio RQ.")
    options = log["options"]
    task_id = task["taskArn"].rsplit("/", 1)[-1]
    stream = f"{options['awslogs-stream-prefix']}/{container['name']}/{task_id}"
    return aws("logs", "get-log-events", "--log-group-name", options["awslogs-group"],
               "--log-stream-name", stream, "--start-from-head", "--limit", "100", "--no-paginate")["events"]


def expected_identities(tasks, templates, rollout_started):
    scheduler, worker = (tasks[process][0] for process in ("scheduler", "worker"))
    created = [datetime.fromisoformat(task["createdAt"]).timestamp() for task in (scheduler, worker)]
    require(min(created) >= rollout_started, "ECS devolvió una tarea RQ anterior a esta promoción.")
    births = [e["timestamp"] / 1000 for e in startup_events(scheduler, templates["scheduler"])
              if e["message"].rstrip().endswith("rq_scheduler.scheduler Registering birth")]
    workers = [match[1] for e in startup_events(worker, templates["worker"])
               if (match := re.search(r"Worker rq:worker:([0-9a-f]{32}) started with PID ", e["message"]))]
    require(len(births) == len(workers) == 1, "Los streams ECS no identificaron un arranque único de scheduler y worker.")
    return {"scheduler_since": created[0], "scheduler_birth_log": births[0],
            "worker_since": created[1], "worker_id": workers[0]}


def successful_pair(samples, *, scheduler_since=0, scheduler_birth_log=None, worker_since=0, worker_id=None):
    first = None
    for sample in samples:
        schedulers = [birth for birth in sample["schedulers"] if birth >= scheduler_since
                      and (scheduler_birth_log is None or abs(birth - scheduler_birth_log) <= 10)]
        workers = [worker for worker in sample["workers"] if worker[1] >= worker_since
                   and (worker_id is None or worker[0] == worker_id)]
        if len(schedulers) != 1 or len(workers) != 1:
            first = None
            continue
        birth, (name, worker_birth, heartbeat, completed) = schedulers[0], workers[0]
        identity = (birth, name, worker_birth)
        if first is None or first[0] != identity:
            first = (identity, sample["at"], heartbeat, completed)
            continue
        interval = sample["at"] - first[1]
        if interval > 20 and heartbeat > first[2] and completed > first[3]:
            return completed - first[3], round(interval)
    return None
