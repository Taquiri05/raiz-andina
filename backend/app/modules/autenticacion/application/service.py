"""Casos de uso de usuarios, sesiones y recuperación de contraseña."""
from datetime import timedelta
from typing import Any

from app.modules.autenticacion.domain.reglas import (
    ROLES_PERSONAL,
    ErrorAutenticacion,
    hash_token_recuperacion,
    usuario_listado,
    usuario_publico,
    validar_rol_requiere_sede,
    verificar_alcance_sede,
)

from .ports import (
    Auditoria,
    Correo,
    EmisorJWT,
    GeneradorToken,
    Reloj,
    RepositorioUsuarios,
    RevocadorJWT,
)


class ServicioAutenticacion:
    """Orquesta autenticación sin conocer Flask, ORM, Redis ni correo real."""

    def __init__(
        self,
        repositorio: RepositorioUsuarios,
        emisor_jwt: EmisorJWT,
        revocador_jwt: RevocadorJWT,
        correo: Correo,
        auditoria: Auditoria,
        reloj: Reloj,
        generador_token: GeneradorToken,
        frontend_url: str,
        minutos_recuperacion: int,
        tiempo_minimo_recuperacion_s: float,
        correo_configurado: bool = True,
    ) -> None:
        self._repositorio = repositorio
        self._emisor_jwt = emisor_jwt
        self._revocador_jwt = revocador_jwt
        self._correo = correo
        self._auditoria = auditoria
        self._reloj = reloj
        self._generador_token = generador_token
        self._frontend_url = frontend_url.rstrip("/")
        self._minutos_recuperacion = minutos_recuperacion
        self._tiempo_minimo_recuperacion_s = tiempo_minimo_recuperacion_s
        self._correo_configurado = correo_configurado

    def autenticar_usuario(self, email: str, password: str) -> dict[str, Any]:
        usuario = self._repositorio.obtener_por_email(email)
        if usuario is None or not self._repositorio.verificar_password(usuario, password):
            raise ErrorAutenticacion("Credenciales inválidas.", 401)
        if not usuario["activo"]:
            raise ErrorAutenticacion("Cuenta desactivada. Contacte al administrador.", 403)

        self._repositorio.actualizar_ultimo_login(usuario["id"], self._reloj.ahora())
        self._auditoria(usuario["id"], usuario["sede_id"], "LOGIN", "usuarios", usuario["id"])
        return {**self._emisor_jwt.emitir_par(usuario), "usuario": usuario_publico(usuario, False)}

    def registrar_cliente(self, datos: dict[str, Any]) -> dict[str, Any]:
        if self._repositorio.obtener_por_email(datos["email"]) is not None:
            raise ErrorAutenticacion("El correo electrónico ya está registrado.", 409, "email")
        usuario = self._repositorio.crear(
            {
                "nombre": datos["nombre"],
                "email": datos["email"],
                "telefono": datos.get("telefono"),
                "rol": "CLIENTE",
                "sede_id": None,
                "activo": True,
                "ultimo_login_at": self._reloj.ahora(),
            },
            datos["password"],
        )
        return {**self._emisor_jwt.emitir_par(usuario), "usuario": usuario_publico(usuario, False)}

    def refrescar_token(self, usuario_id: int) -> dict[str, str]:
        usuario = self._obtener_usuario(usuario_id)
        if not usuario["activo"]:
            raise ErrorAutenticacion("Cuenta desactivada. Contacte al administrador.", 403)
        return {"access_token": self._emisor_jwt.emitir_access(usuario)}

    def cerrar_sesion(self, jti: str, exp_timestamp: int) -> None:
        restantes = exp_timestamp - int(self._reloj.ahora().timestamp())
        self._revocador_jwt.revocar(jti, restantes)

    def obtener_usuario_por_id(self, usuario_id: int, sede_id: int | None = None) -> dict[str, Any]:
        usuario = self._obtener_usuario(usuario_id)
        verificar_alcance_sede(sede_id, usuario.get("sede_id"))
        return usuario_publico(usuario)

    def obtener_perfil(self, usuario_id: int) -> dict[str, Any]:
        usuario = self._obtener_usuario(usuario_id)
        return {clave: usuario[clave] for clave in ("id", "nombre", "email", "rol")}

    def cambiar_password(self, usuario_id: int, password_actual: str, password_nueva: str) -> None:
        usuario = self._obtener_usuario(usuario_id)
        if not self._repositorio.verificar_password(usuario, password_actual):
            raise ErrorAutenticacion("Contraseña actual incorrecta.", 400, "password_actual")
        self._repositorio.cambiar_password(usuario_id, password_nueva)

    def listar_usuarios(self) -> list[dict[str, Any]]:
        return [usuario_listado(usuario) for usuario in self._repositorio.listar()]

    def crear_usuario(self, datos: dict[str, Any], actor_id: int | None = None) -> dict[str, Any]:
        if self._repositorio.obtener_por_email(datos["email"]) is not None:
            raise ErrorAutenticacion("El correo electrónico ya está registrado.", 409, "email")
        validar_rol_requiere_sede(datos["rol"], datos.get("sede_id"))
        usuario = self._repositorio.crear(
            {
                "nombre": datos["nombre"],
                "email": datos["email"],
                "telefono": datos.get("telefono"),
                "rol": datos["rol"],
                "sede_id": datos.get("sede_id"),
                "activo": True,
            },
            datos["password"],
        )
        resultado = usuario_publico(usuario, False)
        self._auditoria(actor_id, usuario.get("sede_id"), "CREAR", "usuarios", usuario["id"], None, resultado)
        return resultado

    def actualizar_usuario(
        self, usuario_id: int, datos: dict[str, Any], actor_id: int | None = None, confirmar_sin_admin: bool = False,
    ) -> dict[str, Any]:
        """Edita nombre, correo y teléfono; el rol no cambia. Un cambio de sede pasa por sus reglas y cierra las sesiones."""
        usuario = self._obtener_usuario(usuario_id)
        if "rol" in datos and datos["rol"] != usuario["rol"]:
            raise ErrorAutenticacion("No se puede cambiar el rol de una cuenta.", 400, "rol", "ROL_INMUTABLE")
        datos = {clave: valor for clave, valor in datos.items() if clave != "rol"}
        if "email" in datos and datos["email"] != usuario["email"]:
            otro = self._repositorio.obtener_por_email(datos["email"])
            if otro is not None and otro["id"] != usuario_id:
                raise ErrorAutenticacion("El correo electrónico ya está registrado.", 409, "email")
        cambia_sede = "sede_id" in datos and datos["sede_id"] != usuario.get("sede_id")
        if cambia_sede:
            self._validar_cambio_de_sede(usuario, datos["sede_id"], confirmar_sin_admin)
        sede_final = datos.get("sede_id", usuario.get("sede_id"))
        validar_rol_requiere_sede(usuario["rol"], sede_final)
        resultado = self._repositorio.actualizar(usuario_id, datos)
        if resultado is None:
            raise ErrorAutenticacion("Usuario no encontrado.", 404)
        antes, despues = resultado
        publico = usuario_publico(despues, False)
        if cambia_sede:
            self._revocador_jwt.revocar_sesiones_usuario(usuario_id)
        self._auditoria(
            actor_id, despues.get("sede_id"), "EDITAR", "usuarios", usuario_id,
            {**usuario_publico(antes), "telefono": antes.get("telefono")},
            {**publico, **({"sesiones_cerradas": True} if cambia_sede else {})},
        )
        return publico

    def cambiar_sede_usuario(
        self, usuario_id: int, sede_id: int, actor_id: int | None = None, confirmar_sin_admin: bool = False,
    ) -> dict[str, Any]:
        """Mueve una cuenta de personal a otra sede activa y cierra sus sesiones (RF-AUT-08)."""
        usuario = self._obtener_usuario(usuario_id)
        if usuario["rol"] not in ROLES_PERSONAL:
            raise ErrorAutenticacion("Solo las cuentas de personal tienen sede.", 400, "sede_id", "ROL_SIN_SEDE")
        if sede_id == usuario.get("sede_id"):
            raise ErrorAutenticacion("La cuenta ya pertenece a esa sede.", 400, "sede_id", "MISMA_SEDE")
        return self.actualizar_usuario(usuario_id, {"sede_id": sede_id}, actor_id, confirmar_sin_admin)

    def cambiar_estado_usuario(
        self, usuario_id: int, activo: bool, actor_id: int | None = None, confirmar_sin_admin: bool = False,
    ) -> None:
        usuario = self._obtener_usuario(usuario_id)
        if not activo and actor_id is not None and actor_id == usuario_id:
            raise ErrorAutenticacion("No puedes desactivar tu propia cuenta.", 409, codigo="AUTODESACTIVACION")
        if not activo and usuario["activo"]:
            self._advertir_sede_sin_administrador(usuario, confirmar_sin_admin)
        resultado = self._repositorio.cambiar_estado(usuario_id, activo)
        if resultado is None:
            raise ErrorAutenticacion("Usuario no encontrado.", 404)
        antes, despues = resultado
        if not activo:
            self._revocador_jwt.revocar_sesiones_usuario(usuario_id)   # ya no puede seguir usando sus tokens
        self._auditoria(
            actor_id,
            despues.get("sede_id"),
            "EDITAR",
            "usuarios",
            usuario_id,
            usuario_publico(antes),
            usuario_publico(despues),
        )

    def restablecer_password_usuario(self, usuario_id: int, actor_id: int | None = None) -> dict[str, Any]:
        """Envía al correo de la cuenta el enlace del flujo de recuperación; nunca devuelve ni genera una contraseña."""
        usuario = self._obtener_usuario(usuario_id)
        if not usuario["activo"]:
            raise ErrorAutenticacion(
                "La cuenta está inactiva. Actívala antes de restablecer su contraseña.", 409, codigo="CUENTA_INACTIVA",
            )
        if not self._correo_configurado:
            self._auditoria(
                actor_id, usuario.get("sede_id"), "EDITAR", "usuarios", usuario_id, None,
                {"id": usuario_id, "restablecimiento": "correo_no_configurado"},
            )
            return {
                "enviado": False,
                "mensaje": "El envío de correos todavía no está configurado en este entorno, por eso no se envió el enlace. "
                           "No se cambió ninguna contraseña.",
            }
        self._enviar_enlace_de_recuperacion(usuario)
        self._auditoria(
            actor_id, usuario.get("sede_id"), "EDITAR", "usuarios", usuario_id, None,
            {"id": usuario_id, "restablecimiento": "enlace_enviado"},
        )
        return {"enviado": True, "mensaje": f"Se envió a {usuario['email']} un enlace para elegir una nueva contraseña."}

    # ---- reglas de gestión de cuentas
    def _validar_cambio_de_sede(self, usuario: dict[str, Any], sede_id: int | None, confirmar_sin_admin: bool) -> None:
        if usuario["rol"] not in ROLES_PERSONAL:
            raise ErrorAutenticacion("Solo las cuentas de personal tienen sede.", 400, "sede_id", "ROL_SIN_SEDE")
        if sede_id is None:
            return  # `validar_rol_requiere_sede` lo rechaza con su mensaje
        activa = self._repositorio.sede_activa(sede_id)
        if activa is None:
            raise ErrorAutenticacion("La sede elegida no existe.", 400, "sede_id", "SEDE_INEXISTENTE")
        if not activa:
            raise ErrorAutenticacion("Solo se puede mover una cuenta a una sede activa.", 409, "sede_id", "SEDE_INACTIVA")
        if usuario["rol"] in ("COCINA", "MOZO"):
            trabajo = self._repositorio.trabajo_en_curso(usuario)
            if trabajo:
                raise ErrorAutenticacion(
                    _mensaje_trabajo_en_curso(usuario["rol"], trabajo), 409, "sede_id", "TRABAJO_EN_CURSO", trabajo,
                )
        self._advertir_sede_sin_administrador(usuario, confirmar_sin_admin)

    def _advertir_sede_sin_administrador(self, usuario: dict[str, Any], confirmar_sin_admin: bool) -> None:
        """Una sede activa no debe quedar sin Administrador de sede activo salvo confirmación explícita."""
        if usuario["rol"] != "ADMIN_SEDE" or not usuario["activo"] or usuario.get("sede_id") is None:
            return
        if not self._repositorio.sede_activa(usuario["sede_id"]):
            return
        if self._repositorio.contar_admins_activos(usuario["sede_id"], usuario["id"]) == 0 and not confirmar_sin_admin:
            raise ErrorAutenticacion(
                "Esta es la única cuenta de Administrador de sede activa de su sede. Si continúas, la sede quedará "
                "sin administrador.",
                409, codigo="SEDE_SIN_ADMIN",
                detalle={"requiere_confirmacion": True, "sede_id": usuario["sede_id"]},
            )

    def solicitar_recuperacion(self, email: str) -> None:
        inicio = self._reloj.monotonic()
        usuario = self._repositorio.obtener_por_email(email)
        if usuario is not None and usuario["activo"]:
            self._enviar_enlace_de_recuperacion(usuario)
        restante = self._tiempo_minimo_recuperacion_s - (self._reloj.monotonic() - inicio)
        if restante > 0:
            self._reloj.dormir(restante)

    def _enviar_enlace_de_recuperacion(self, usuario: dict[str, Any]) -> None:
        """Flujo de recuperación existente: invalida los enlaces previos, crea el token y lo envía por correo."""
        ahora = self._reloj.ahora()
        self._repositorio.invalidar_tokens_recuperacion(usuario["id"], ahora)
        token = self._generador_token.generar()
        self._repositorio.crear_token_recuperacion(
            usuario["id"],
            hash_token_recuperacion(token),
            ahora + timedelta(minutes=self._minutos_recuperacion),
        )
        enlace = f"{self._frontend_url}/restablecer-contrasena?token={token}"
        self._correo.enviar(
            usuario["email"],
            "Restablece tu contraseña — Raíz Andina",
            f"Hola {usuario['nombre']},\n\n"
            "Usa este enlace para elegir una nueva contraseña "
            "(vale 30 minutos y solo se puede usar una vez):\n"
            f"{enlace}\n\nSi no lo pediste, ignora este correo.",
        )

    def restablecer_password(self, token: str, nueva_password: str) -> None:
        usuario_id = self._repositorio.consumir_token_recuperacion(
            hash_token_recuperacion(token), self._reloj.ahora()
        )
        if usuario_id is None:
            raise ErrorAutenticacion(
                "El enlace no es válido o ya venció. Solicita uno nuevo.", 400, "token"
            )
        self._repositorio.cambiar_password(usuario_id, nueva_password)

    def _obtener_usuario(self, usuario_id: int) -> dict[str, Any]:
        usuario = self._repositorio.obtener_por_id(usuario_id)
        if usuario is None:
            raise ErrorAutenticacion("Usuario no encontrado.", 404)
        return usuario


def _mensaje_trabajo_en_curso(rol: str, trabajo: dict[str, int]) -> str:
    if rol == "MOZO":
        n = trabajo["cuentas_abiertas"]
        plural = "s" if n != 1 else ""
        return (f"El mozo tiene {n} cuenta{plural} de mesa abierta{plural} en su sede actual. "
                "Ciérrelas o transfiéralas antes de cambiarlo de sede.")
    n = trabajo["pedidos_en_cocina"]
    return (f"La sede actual tiene {n} pedido{'s' if n != 1 else ''} por preparar o en preparación. "
            "Termínelos antes de cambiar la cuenta de Cocina de sede.")
