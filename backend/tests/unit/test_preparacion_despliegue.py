"""Rotación de Cloudinary sin pérdidas y archivos de despliegue en ECS, sin red."""
import json

import pytest

from scripts import preparar_despliegue_ecs as ecs
from scripts import verificar_cloudinary as nube

CUENTA = "000000000000"
DIGEST = "sha256:" + "a" * 64


class _Cloudinary:
    def __init__(self, paginas, falla=False):
        self.paginas, self.falla, self.llamadas = list(paginas), falla, []

    def ping(self):
        if self.falla:
            raise PermissionError("clave-secreta-en-el-mensaje")

    def resources(self, **opciones):
        self.llamadas.append(opciones)
        return self.paginas.pop(0)


def _pagina(*nombres, cursor=None, version=1):
    pagina = {"resources": [{"public_id": n, "version": version, "bytes": 10} for n in nombres]}
    return pagina | ({"next_cursor": cursor} if cursor else {})


class TestCloudinary:
    def test_inventario_recorre_las_paginas_y_comparar_acepta_lo_nuevo(self, tmp_path):
        archivo = str(tmp_path / "inventario.json")
        antes = _Cloudinary([_pagina("a", cursor="s"), _pagina("b")])
        assert nube.main(["inventario", archivo], cliente=antes, nube="demo") == 0
        assert antes.llamadas[1]["next_cursor"] == "s"
        despues = _Cloudinary([_pagina("a", "b", "c")])
        assert nube.main(["comparar", archivo], cliente=despues, nube="demo") == 0

    @pytest.mark.parametrize("pagina,nombre", [
        (_pagina("a"), "demo"), (_pagina("a", "b", version=2), "demo"), (_pagina("a", "b"), "otra"),
    ])
    def test_perdida_cambio_u_otra_nube_no_cumple(self, tmp_path, pagina, nombre):
        archivo = str(tmp_path / "inventario.json")
        assert nube.main(["inventario", archivo], cliente=_Cloudinary([_pagina("a", "b")]), nube="demo") == 0
        assert nube.main(["comparar", archivo], cliente=_Cloudinary([pagina]), nube=nombre) == 1

    def test_no_sobrescribe_el_inventario_ni_escribe_en_el_repositorio(self, tmp_path):
        archivo = tmp_path / "inventario.json"
        archivo.write_text("{}", encoding="utf-8")
        assert nube.main(["inventario", str(archivo)], cliente=_Cloudinary([]), nube="demo") == 2
        assert archivo.read_text(encoding="utf-8") == "{}"
        dentro = nube.REPOSITORIO / "inventario-prohibido.json"
        assert nube.main(["inventario", str(dentro)], cliente=_Cloudinary([]), nube="demo") == 2
        assert not dentro.exists()

    def test_clave_rechazada_no_muestra_el_mensaje_del_proveedor(self, tmp_path, capsys):
        archivo = str(tmp_path / "inventario.json")
        assert nube.main(["inventario", archivo], cliente=_Cloudinary([], falla=True), nube="demo") == 1
        assert "clave-secreta" not in capsys.readouterr().out


def _definicion(servicio):
    return {
        "family": f"raiz-andina-{servicio}", "revision": 2, "status": "ACTIVE", "cpu": "256", "memory": "512",
        "containerDefinitions": [{
            "name": servicio, "image": "registro/raiz-andina/backend@sha256:" + "b" * 64,
            "environment": [{"name": "MAIL_BACKEND", "value": "archivo"},
                            {"name": "FRONTEND_URL", "value": "https://anterior.example.com"}],
            "secrets": [{"name": "REDIS_URL", "valueFrom": "arn:existente"}],
        }],
    }


def _consultor(parametros=()):
    def consultar(*args):
        assert args[:2] in ecs.CONSULTAS
        if args[:2] == ("ecr", "describe-images"):
            return {"imageDetails": [{}]}
        if args[:2] == ("ssm", "describe-parameters"):
            return {"Parameters": [{"Name": n} for n in parametros]}
        if args[:2] == ("ecs", "describe-services"):
            return {"services": [{"serviceName": f"raiz-andina-{s}", "taskDefinition":
                    f"arn:aws:ecs:us-east-2:{CUENTA}:task-definition/raiz-andina-{s}:2"} for s in ecs.SERVICIOS]}
        if args[:2] == ("elbv2", "describe-load-balancers"):
            return {"LoadBalancers": [{"Scheme": "internal",
                    "AvailabilityZones": [{"SubnetId": "subnet-b"}, {"SubnetId": "subnet-a"}]}]}
        if args[:2] == ("ec2", "describe-subnets"):
            return {"Subnets": [{"CidrBlock": "10.0.21.0/24"}, {"CidrBlock": "10.0.20.0/24"}]}
        servicio = args[-1].rsplit("raiz-andina-", 1)[1].split(":")[0]
        return {"taskDefinition": _definicion(servicio)}

    return consultar


PARAMETROS = [f"/raiz-andina/runtime/web/{n}" for n in (*ecs.CLOUDINARY, "MP_ACCESS_TOKEN")] + [
    "/raiz-andina/runtime/worker/MP_ACCESS_TOKEN"]


def _generar(tmp_path, *extra, parametros=PARAMETROS):
    codigo = ecs.main(["revisiones", "--digest", DIGEST, "--salida", str(tmp_path), *extra],
                      consultar=_consultor(parametros))
    return codigo, {s: json.loads((tmp_path / f"{s}.json").read_text(encoding="utf-8"))["containerDefinitions"][0]
                    for s in ecs.SERVICIOS if (tmp_path / f"{s}.json").exists()}


def _secretos(contenedor):
    return {s["name"] for s in contenedor["secrets"]}


class TestRevisiones:
    def test_por_defecto_solo_cambia_imagen_y_conciliacion(self, tmp_path):
        codigo, definiciones = _generar(tmp_path)
        assert codigo == 0
        for contenedor in definiciones.values():
            assert contenedor["image"].endswith("@" + DIGEST) and _secretos(contenedor) == {"REDIS_URL"}
            variables = {v["name"]: v["value"] for v in contenedor["environment"]}
            assert variables["FRONTEND_URL"] == "https://anterior.example.com"
        worker = {v["name"]: v["value"] for v in definiciones["worker"]["environment"]}
        assert worker["PAGOS_CONCILIACION_MAX_INTENTOS"] == "15"

    def test_cloudinary_solo_en_web_y_origen_explicito(self, tmp_path):
        codigo, definiciones = _generar(tmp_path, "--cloudinary", "--origen", "https://raiz-andina.com")
        assert codigo == 0
        assert _secretos(definiciones["web"]) == {"REDIS_URL", *ecs.CLOUDINARY}
        assert _secretos(definiciones["worker"]) == {"REDIS_URL"}
        assert {"name": "CORS_ORIGINS", "value": "https://raiz-andina.com"} in definiciones["web"]["environment"]

    def test_ip_de_cloudfront_confia_solo_en_las_subredes_del_alb_y_solo_en_web(self, tmp_path):
        codigo, definiciones = _generar(tmp_path, "--ip-cliente-cloudfront")
        assert codigo == 0
        web = {v["name"]: v["value"] for v in definiciones["web"]["environment"]}
        assert web["TRUSTED_PROXY_CIDRS"] == "10.0.20.0/24,10.0.21.0/24"
        for servicio in ("worker", "scheduler"):
            assert "TRUSTED_PROXY_CIDRS" not in {v["name"] for v in definiciones[servicio]["environment"]}

    def test_dos_origenes_y_limite_de_login(self, tmp_path):
        codigo, definiciones = _generar(tmp_path, "--origen", "https://raiz-andina.com",
                                        "--origen", "https://raiz-andina-33q.pages.dev", "--limite-login", "20 per minute")
        assert codigo == 0
        for servicio, contenedor in definiciones.items():
            variables = {v["name"]: v["value"] for v in contenedor["environment"]}
            assert variables["FRONTEND_URL"] == "https://raiz-andina.com"
            assert variables["CORS_ORIGINS"] == "https://raiz-andina.com,https://raiz-andina-33q.pages.dev"
            assert variables.get("RATELIMIT_LOGIN") == ("20 per minute" if servicio == "web" else None)

    @pytest.mark.parametrize("extra", [
        ("--origen", "https://raiz-andina.com/"), ("--origen", "http://raiz-andina.com"),
        ("--limite-login", "1000 per minute"), ("--limite-login", "20 per second"),
    ])
    def test_origen_o_limite_invalido_no_genera(self, tmp_path, extra):
        assert _generar(tmp_path, *extra) == (1, {})

    def test_mercadopago_exige_declarar_la_rotacion(self, tmp_path):
        assert _generar(tmp_path, "--mercadopago") == (1, {})

    def test_mercadopago_rotado_va_a_web_y_worker_sin_secreto_de_webhook(self, tmp_path):
        codigo, definiciones = _generar(tmp_path, "--mercadopago", "--mp-rotado")
        assert codigo == 0
        assert _secretos(definiciones["web"]) == {"REDIS_URL", "MP_ACCESS_TOKEN"}
        assert _secretos(definiciones["worker"]) == {"REDIS_URL", "MP_ACCESS_TOKEN"}
        assert _secretos(definiciones["scheduler"]) == {"REDIS_URL"}

    def test_parametro_ausente_detiene_sin_generar(self, tmp_path):
        assert _generar(tmp_path, "--cloudinary", parametros=[]) == (1, {})

    def test_no_permite_comandos_que_escriben(self):
        with pytest.raises(ecs.PreparacionError):
            ecs.crear_cliente("perfil", "us-east-2")("ecs", "update-service")


class TestPlantilla:
    def _plantilla(self):
        return {"Resources": {logico: {"Type": "AWS::ECS::Service", "Properties": {
            "TaskDefinition": "anterior", "DesiredCount": 1}} for logico in ecs.RECURSOS.values()}}

    def _arns(self):
        return {s: f"arn:aws:ecs:us-east-2:{CUENTA}:task-definition/raiz-andina-{s}:3" for s in ecs.SERVICIOS}

    def test_solo_cambia_las_definiciones(self):
        original = self._plantilla()
        nueva = ecs.cambiar_plantilla(original, self._arns())
        assert original == self._plantilla()
        for servicio, logico in ecs.RECURSOS.items():
            assert nueva["Resources"][logico]["Properties"] == {
                "TaskDefinition": self._arns()[servicio], "DesiredCount": 1}

    def test_arn_de_otro_servicio_se_rechaza(self):
        arns = self._arns() | {"web": self._arns()["worker"]}
        with pytest.raises(ecs.PreparacionError):
            ecs.cambiar_plantilla(self._plantilla(), arns)
