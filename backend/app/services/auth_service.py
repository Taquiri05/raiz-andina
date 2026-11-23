"""Fachada compatible del módulo Autenticación."""
from app.modules.autenticacion.bootstrap import crear_servicio_autenticacion
from app.modules.autenticacion.domain.reglas import (
    ErrorAutenticacion,
    ROLES_QUE_REQUIEREN_SEDE,
    hash_token_recuperacion,
)
from app.utils.exceptions import ServiceError


def _delegar(funcion, *args, **kwargs):
    try:
        return funcion(*args, **kwargs)
    except ErrorAutenticacion as error:
        raise ServiceError(error.mensaje, error.status_code, campo=error.campo) from error


def autenticar_usuario(email, password): return _delegar(crear_servicio_autenticacion().autenticar_usuario, email, password)
def registrar_cliente(datos): return _delegar(crear_servicio_autenticacion().registrar_cliente, datos)
def refrescar_token(usuario_id): return _delegar(crear_servicio_autenticacion().refrescar_token, usuario_id)
def cerrar_sesion(jti, exp_timestamp): return _delegar(crear_servicio_autenticacion().cerrar_sesion, jti, exp_timestamp)
def obtener_usuario_por_id(usuario_id, sede_id=None): return _delegar(crear_servicio_autenticacion().obtener_usuario_por_id, usuario_id, sede_id)
def obtener_perfil(usuario_id): return _delegar(crear_servicio_autenticacion().obtener_perfil, usuario_id)
def cambiar_password(usuario_id, password_actual, password_nueva): return _delegar(crear_servicio_autenticacion().cambiar_password, usuario_id, password_actual, password_nueva)
def listar_usuarios(): return _delegar(crear_servicio_autenticacion().listar_usuarios)
def crear_usuario(datos, actor_id=None): return _delegar(crear_servicio_autenticacion().crear_usuario, datos, actor_id)
def actualizar_usuario(usuario_id, datos, actor_id=None, confirmar_sin_admin=False): return _delegar(crear_servicio_autenticacion().actualizar_usuario, usuario_id, datos, actor_id, confirmar_sin_admin)
def cambiar_estado_usuario(usuario_id, activo, actor_id=None, confirmar_sin_admin=False): return _delegar(crear_servicio_autenticacion().cambiar_estado_usuario, usuario_id, activo, actor_id, confirmar_sin_admin)
def solicitar_recuperacion(email): return _delegar(crear_servicio_autenticacion().solicitar_recuperacion, email)
def restablecer_password(token, nueva_password): return _delegar(crear_servicio_autenticacion().restablecer_password, token, nueva_password)
def _hash_token(token): return hash_token_recuperacion(token)
