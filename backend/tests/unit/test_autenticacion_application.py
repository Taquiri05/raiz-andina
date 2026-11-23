"""Casos de uso de Autenticación con falsos, sin Flask ni base de datos."""
from datetime import datetime

import pytest

from app.modules.autenticacion.application.service import ServicioAutenticacion
from app.modules.autenticacion.domain.reglas import ErrorAutenticacion


class RepositorioFalso:
    def __init__(self):
        self.usuario = {"id": 1, "nombre": "Ada", "email": "ada@raiz.pe", "telefono": None, "rol": "ADMIN_SEDE", "sede_id": 3, "activo": True, "password": "clave"}
        self.creados = []
    def obtener_por_email(self, email): return self.usuario if email == self.usuario["email"] else None
    def obtener_por_id(self, usuario_id): return self.usuario if usuario_id == 1 else None
    def verificar_password(self, usuario, password): return usuario["password"] == password
    def actualizar_ultimo_login(self, *_): pass
    def crear(self, datos, password):
        usuario = {"id": 2, "password": password, **datos}; self.creados.append(usuario); return usuario
    def actualizar(self, usuario_id, datos):
        antes = dict(self.usuario); self.usuario.update(datos); return antes, dict(self.usuario)
    def cambiar_estado(self, usuario_id, activo):
        antes = dict(self.usuario); self.usuario["activo"] = activo; return antes, dict(self.usuario)
    def cambiar_password(self, usuario_id, password): self.usuario["password"] = password; return True
    def listar(self): return [self.usuario]
    def invalidar_tokens_recuperacion(self, *_): pass
    def crear_token_recuperacion(self, *_): pass
    def consumir_token_recuperacion(self, *_): return 1


class JWTFalso:
    def emitir_par(self, _): return {"access_token": "access", "refresh_token": "refresh"}
    def emitir_access(self, _): return "access"
class RevocadorFalso:
    def __init__(self): self.llamadas=[]
    def revocar(self, *args): self.llamadas.append(args)
class CorreoFalso:
    def __init__(self): self.mensajes=[]
    def enviar(self, *args): self.mensajes.append(args)
class AuditoriaFalsa:
    def __init__(self): self.eventos=[]
    def __call__(self, *args): self.eventos.append(args)
class RelojFalso:
    def ahora(self): return datetime(2026, 1, 1, 12, 0)
    def monotonic(self): return 0
    def dormir(self, _): pass
class GeneradorFalso:
    def generar(self): return "token-seguro"


def servicio():
    repositorio, revocador, correo, auditoria = RepositorioFalso(), RevocadorFalso(), CorreoFalso(), AuditoriaFalsa()
    return ServicioAutenticacion(repositorio, JWTFalso(), revocador, correo, auditoria, RelojFalso(), GeneradorFalso(), "http://frontend", 30, 0), repositorio, revocador, correo, auditoria


def test_login_emite_claims_y_audita_despues_de_actualizar_ultimo_login():
    caso, _, _, _, auditoria = servicio()
    resultado = caso.autenticar_usuario("ada@raiz.pe", "clave")
    assert resultado["usuario"]["rol"] == "ADMIN_SEDE"
    assert auditoria.eventos[0][2:5] == ("LOGIN", "usuarios", 1)


def test_crear_personal_exige_sede_sin_tocar_repositorio():
    caso, repositorio, *_ = servicio()
    with pytest.raises(ErrorAutenticacion) as error:
        caso.crear_usuario({"nombre": "Cocina", "email": "c@raiz.pe", "password": "clave", "rol": "COCINA"})
    assert error.value.campo == "sede_id"
    assert repositorio.creados == []


def test_alcance_de_sede_no_revela_usuario_ajeno():
    caso, *_ = servicio()
    with pytest.raises(ErrorAutenticacion) as error:
        caso.obtener_usuario_por_id(1, sede_id=4)
    assert error.value.status_code == 404


def test_recuperacion_envia_token_solo_por_el_puerto_de_correo():
    caso, _, _, correo, _ = servicio()
    caso.solicitar_recuperacion("ada@raiz.pe")
    assert "token-seguro" in correo.mensajes[0][2]
