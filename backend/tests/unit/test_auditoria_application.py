"""Reglas best-effort de auditoría sin Flask ni ORM."""
from app.core.application.auditoria import ServicioAuditoria


class RepositorioFalso:
    def __init__(self, falla=False): self.eventos = []; self.falla = falla
    def rol_actor(self, _): return "SUPER_ADMIN"
    def guardar(self, evento):
        if self.falla: raise RuntimeError("falla")
        self.eventos.append(evento)
    def listar(self, filtros): return {"items": [], **filtros, "total": 0, "pages": 0}


def test_fallo_de_auditoria_no_sale_del_servicio():
    servicio = ServicioAuditoria(RepositorioFalso(falla=True))
    assert servicio.registrar(1, None, "CREAR", "usuarios", 1, {"nombre": "Antes"}, {"nombre": "Después"}) is None


def test_filtra_secretos_antes_de_entregar_el_evento():
    repositorio = RepositorioFalso()
    ServicioAuditoria(repositorio).registrar(1, None, "EDITAR", "usuarios", 1, {"password": "secreto"}, {"nombre": "Ada", "token": "secreto"})
    assert repositorio.eventos[0]["datos_antes"] == {}
    assert repositorio.eventos[0]["datos_despues"] == {"nombre": "Ada"}
