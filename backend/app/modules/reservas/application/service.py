"""Casos de uso de Reservas, independientes de Flask y SQLAlchemy."""
from datetime import date, datetime, time, timedelta

from app.core.domain.codigos import INTENTOS_CODIGO_RESERVA, generar_codigo_reserva
from app.core.domain.tiempo import formatear_hora_12h
from app.core.domain.paginacion import Paginacion, pagina_de

from app.modules.reservas.domain.reglas import (
    ErrorReglaReserva,
    DURACION_RESERVA_MIN,
    TOLERANCIA_NO_SHOW_MIN,
    ANTICIPACION_RESERVA_MIN,
    CAPACIDAD_MAXIMA_MESA,
    anticipacion_suficiente,
    validar_anticipacion_minima,
    hora_dentro_del_horario,
    validar_horario_sede,
    capacidad_requerida,
    hora_fin,
    mesa_admite,
    parametro_minutos,
    sin_llegada_vencida,
    validar_marca_de_llegada,
    puede_transicionar,
    TRANSICIONES_VALIDAS,
    se_solapan,
    validar_cancelacion,
    validar_fecha_y_hora_futuras,
)

from app.modules.reservas.domain.acceso import (
    CredencialReserva,
    autoriza_acceso,
    error_reserva_no_encontrada,
    generar_token_reserva,
    hash_token_reserva,
    tiene_dueno,
    vista_publica,
)

from .ports import RepositorioReservas
from app.core.domain.tiempo import ahora_columna


class ServicioReservas:
    """Orquesta las reglas de mesas y reservas mediante puertos."""

    def __init__(
        self,
        repositorio: RepositorioReservas,
        reloj=ahora_columna,
        publicar=None,
        conversion=None,
        publicar_disponibilidad=None,
        auditoria=None,
    ) -> None:
        self._repositorio = repositorio
        # Registro de auditoría de las operaciones administrativas sobre mesas (RN-16); opcional en pruebas.
        self._auditoria = auditoria or (lambda *args, **kwargs: None)
        self._reloj = reloj
        # Puerto opcional (HU-38): marca CONVERTIDA la entrada de lista de espera de quien reserva,
        # en la misma transacción. Reservas no conoce el módulo que lo implementa.
        self._conversion = conversion
        # Recibe {'sede_id', 'fecha'} (post-commit) cuando pudo liberarse disponibilidad; canal aparte
        # del de eventos de reserva para no alterar sus contratos.
        self._publicar_disponibilidad = publicar_disponibilidad or (lambda datos: None)
        # Recibe (evento, datos) y solo se invoca después de confirmar la escritura.
        self._publicar = publicar or (lambda evento, datos: None)

    def _duracion_min(self) -> int:
        return parametro_minutos(
            self._repositorio.obtener_parametro("reserva_duracion_min", "90"),
            DURACION_RESERVA_MIN,
        )

    def _tolerancia_min(self) -> int:
        return parametro_minutos(
            self._repositorio.obtener_parametro("reserva_tolerancia_min", "15"),
            TOLERANCIA_NO_SHOW_MIN,
        )

    def _avisar(self, evento: str, reserva_id: int, **extra) -> None:
        """Publica un evento de reserva (post-commit) con lo mínimo para notificar."""
        datos = self._repositorio.datos_para_aviso(reserva_id)
        if datos is None or (evento == "reserva_cancelada" and datos["estado"] != "cancelada"):
            return
        self._publicar(evento, {**datos, **extra})
        if evento == "reserva_cancelada":
            self._disponibilidad_cambiada(datos["sede_id"], datos["fecha"])

    def _disponibilidad_cambiada(self, sede_id: int, fecha: str | None) -> None:
        """Avisa (post-commit) que pudo liberarse disponibilidad; `fecha` None = cualquier fecha de la sede."""
        self._publicar_disponibilidad({"sede_id": sede_id, "fecha": fecha})

    def _anticipacion_min(self) -> int:
        return parametro_minutos(
            self._repositorio.obtener_parametro("reserva_anticipacion_min", "60"),
            ANTICIPACION_RESERVA_MIN,
        )

    def _horario_sede(self, sede_id: int) -> tuple[time, time]:
        """Horario de atención de la sede; si no existe, usa los parámetros heredados."""
        horario = self._repositorio.horario_sede(sede_id)
        if horario is not None:
            return horario
        try:
            return (
                datetime.strptime(
                    self._repositorio.obtener_parametro("horario_apertura", "12:00"), "%H:%M"
                ).time(),
                datetime.strptime(
                    self._repositorio.obtener_parametro("horario_cierre", "22:00"), "%H:%M"
                ).time(),
            )
        except ValueError:
            return time(12, 0), time(22, 0)

    def _validar_sede_activa(self, sede_id: int) -> None:
        if not self._repositorio.sede_activa(sede_id):
            if self._repositorio.horario_sede(sede_id) is None:  # la sede no existe
                raise ErrorReglaReserva("Sede no disponible.", 404, campo="sede_id")
            # Sede desactivada: mismo 409 y cuerpo que Pedidos y la lista de espera.
            raise ErrorReglaReserva("Esa sede ya no está disponible.", 409, campo="sede_id", codigo="SEDE_INACTIVA")

    def listar_mesas(
        self, solo_activas: bool = True, sede_id: int | None = None
    ) -> list[dict]:
        return self._repositorio.listar_mesas(solo_activas, sede_id)

    def obtener_mesa(self, mesa_id: int, sede_id: int | None = None) -> dict:
        mesa = self._repositorio.obtener_mesa(mesa_id, sede_id)
        if mesa is None:
            raise ErrorReglaReserva("Mesa no encontrada.", 404)
        return mesa

    def _validar_capacidad(self, capacidad: int) -> None:
        if not 1 <= capacidad <= CAPACIDAD_MAXIMA_MESA:
            raise ErrorReglaReserva(
                f"La capacidad debe estar entre 1 y {CAPACIDAD_MAXIMA_MESA} personas.", 422, campo="capacidad"
            )

    def _exigir_mesa_sin_compromisos(self, mesa: dict, accion: str) -> None:
        """No se desactiva ni se reduce una mesa con cuenta abierta o con reservas futuras (pendientes o confirmadas)."""
        if self._repositorio.mesa_en_uso(mesa["id"]):
            raise ErrorReglaReserva(
                f"No se puede {accion} la mesa {mesa['numero']}: tiene una cuenta abierta o está ocupada. Ciérrala o libérala primero.",
                409, campo="mesa", codigo="MESA_EN_USO",
            )
        futuras = self._repositorio.reservas_futuras_de_mesa(mesa["id"], self._reloj())
        if futuras:
            proxima = futuras[0]
            raise ErrorReglaReserva(
                f"No se puede {accion} la mesa {mesa['numero']}: tiene {len(futuras)} reserva(s) futura(s); la próxima es el "
                f"{proxima['fecha'].strftime('%d/%m/%Y')} a las {formatear_hora_12h(proxima['hora'])} ({proxima['codigo_confirmacion']}). "
                "Cancélalas o espera a que pasen.",
                409, campo="mesa", codigo="MESA_CON_RESERVAS",
            )

    def crear_mesa(self, datos: dict, sede_id: int, actor_id: int | None = None) -> dict:
        self._validar_sede_activa(sede_id)
        self._validar_capacidad(datos["capacidad"])
        if self._repositorio.existe_numero_mesa(datos["numero"], sede_id):
            raise ErrorReglaReserva("Ya existe una mesa con ese número en la sede.", 409, campo="numero")
        creada = self._repositorio.crear_mesa(datos, sede_id)
        self._disponibilidad_cambiada(sede_id, None)
        self._auditoria(actor_id, sede_id, "CREAR", "mesa", creada["id"], datos_antes=None, datos_despues=creada)
        return creada

    def actualizar_mesa(
        self, mesa_id: int, datos: dict, sede_id: int | None = None, actor_id: int | None = None
    ) -> dict:
        mesa = self.obtener_mesa(mesa_id, sede_id)
        if "capacidad" in datos:
            self._validar_capacidad(datos["capacidad"])
            if datos["capacidad"] < mesa["capacidad"]:
                self._exigir_mesa_sin_compromisos(mesa, "reducir la capacidad de")
        if (
            "numero" in datos
            and datos["numero"] != mesa["numero"]
            and self._repositorio.existe_numero_mesa(
                datos["numero"], mesa["sede_id"], mesa_id
            )
        ):
            raise ErrorReglaReserva("Ya existe una mesa con ese número en la sede.", 409, campo="numero")
        actualizada = self._repositorio.actualizar_mesa(mesa_id, datos, sede_id)
        if actualizada is None:
            raise ErrorReglaReserva("Mesa no encontrada.", 404)
        if "capacidad" in datos or "tipo_ocasion" in datos:
            self._disponibilidad_cambiada(actualizada["sede_id"], None)
        self._auditoria(actor_id, actualizada["sede_id"], "EDITAR", "mesa", mesa_id, datos_antes=mesa, datos_despues=actualizada)
        return actualizada

    def cambiar_estado_mesa(
        self, mesa_id: int, activo: bool, sede_id: int | None = None, actor_id: int | None = None
    ) -> None:
        mesa = self.obtener_mesa(mesa_id, sede_id)
        if not activo and mesa["activo"]:
            self._exigir_mesa_sin_compromisos(mesa, "desactivar")
        if not self._repositorio.cambiar_estado_mesa(mesa_id, activo, sede_id):
            raise ErrorReglaReserva("Mesa no encontrada.", 404)
        if activo:
            self._disponibilidad_cambiada(mesa["sede_id"], None)
        if mesa["activo"] != activo:
            self._auditoria(
                actor_id, mesa["sede_id"], "EDITAR", "mesa", mesa_id,
                datos_antes={"id": mesa_id, "activo": mesa["activo"]}, datos_despues={"id": mesa_id, "activo": activo},
            )

    def _bloqueo_horas(self) -> int:
        return int(self._repositorio.obtener_parametro("bloqueo_reserva_horas", "2"))

    def _cancelacion_min_horas(self) -> int:
        return int(self._repositorio.obtener_parametro("cancelacion_min_horas", "1"))

    def _mesa_disponible(
        self,
        mesa: dict,
        sede_id: int,
        fecha: date,
        hora: time,
        bloqueo_horas: int,
        *,
        bloquear: bool,
    ) -> bool:
        if not mesa.get("activo", False) or mesa.get("sede_id") != sede_id:
            return False
        reservas = self._repositorio.listar_reservas_activas(
            mesa["id"], sede_id, fecha, bloquear=bloquear
        )
        return not any(se_solapan(fecha, hora, bloqueo_horas, reserva) for reserva in reservas)

    def asignar_mesa_automatica(
        self,
        sede_id: int,
        fecha: date,
        hora: time,
        num_personas: int,
        tipo_ocasion: str,
        *,
        bloquear: bool = False,
    ) -> dict | None:
        capacidad = capacidad_requerida(num_personas, tipo_ocasion)
        mesas = self._repositorio.listar_mesas_candidatas(
            sede_id, tipo_ocasion, capacidad, bloquear=bloquear
        )
        bloqueo_horas = self._bloqueo_horas()
        for mesa in mesas:
            if mesa_admite(mesa, num_personas, tipo_ocasion) and self._mesa_disponible(
                mesa, sede_id, fecha, hora, bloqueo_horas, bloquear=bloquear
            ):
                return mesa
        return None

    def contar_mesas_disponibles(
        self, sede_id: int, fecha: date, hora: time, num_personas: int, tipo_ocasion: str
    ) -> int:
        """Cuántas mesas adecuadas están libres en la franja (solo lectura, sin bloqueos).

        Misma lógica que `asignar_mesa_automatica`, pero contando en lugar de elegir (HU-38).
        """
        capacidad = capacidad_requerida(num_personas, tipo_ocasion)
        bloqueo_horas = self._bloqueo_horas()
        return sum(
            1
            for mesa in self._repositorio.listar_mesas_candidatas(
                sede_id, tipo_ocasion, capacidad, bloquear=False
            )
            if mesa_admite(mesa, num_personas, tipo_ocasion)
            and self._mesa_disponible(mesa, sede_id, fecha, hora, bloqueo_horas, bloquear=False)
        )

    def existe_mesa_adecuada(self, sede_id: int, num_personas: int, tipo_ocasion: str) -> bool:
        """¿Alguna mesa activa de la sede alcanza para la solicitud, esté libre o no?"""
        capacidad = capacidad_requerida(num_personas, tipo_ocasion)
        return any(
            mesa_admite(mesa, num_personas, tipo_ocasion)
            for mesa in self._repositorio.listar_mesas_candidatas(
                sede_id, tipo_ocasion, capacidad, bloquear=False
            )
        )

    def anticipacion_minutos(self) -> int:
        return self._anticipacion_min()

    def bloqueo_minutos(self) -> int:
        """Duración de la franja que una reserva bloquea en su mesa (`bloqueo_reserva_horas`)."""
        return self._bloqueo_horas() * 60

    def validar_horario(self, sede_id: int, hora: time) -> None:
        """RN-12: la hora cae dentro del horario de la sede (mismos errores que reservar)."""
        validar_horario_sede(hora, *self._horario_sede(sede_id))

    def validar_anticipacion(self, fecha: date, hora: time) -> None:
        """RN-12: anticipación mínima (mismos errores que reservar)."""
        validar_anticipacion_minima(fecha, hora, self._reloj(), self._anticipacion_min())

    def validar_disponibilidad_mesa(
        self, mesa_id: int, sede_id: int, fecha: date, hora: time
    ) -> bool:
        mesa = self._repositorio.obtener_mesa(mesa_id, sede_id)
        if mesa is None:
            return False
        return self._mesa_disponible(
            mesa, sede_id, fecha, hora, self._bloqueo_horas(), bloquear=False
        )

    def consultar_disponibilidad(
        self,
        sede_id: int,
        fecha: date,
        tipo_ocasion: str,
        num_personas: int,
        hora: time | None = None,
    ) -> dict:
        self._validar_sede_activa(sede_id)
        if fecha < self._reloj().date():
            raise ErrorReglaReserva(
                "No se pueden consultar fechas pasadas.", 400, campo="fecha"
            )
        anticipacion = self._anticipacion_min()
        ahora = self._reloj()
        apertura, cierre = self._horario_sede(sede_id)
        if hora is not None:
            if not hora_dentro_del_horario(hora, apertura, cierre) or not anticipacion_suficiente(
                fecha, hora, ahora, anticipacion
            ):
                return {"disponible": False}
            mesa = self.asignar_mesa_automatica(
                sede_id, fecha, hora, num_personas, tipo_ocasion
            )
            return {"disponible": mesa is not None}

        horarios = []
        actual = datetime.combine(fecha, apertura)
        limite = datetime.combine(fecha, cierre)
        if cierre <= apertura:  # el horario cruza la medianoche
            limite += timedelta(days=1)
        while actual <= limite:
            if anticipacion_suficiente(
                actual.date(), actual.time(), ahora, anticipacion
            ) and self.asignar_mesa_automatica(
                sede_id, actual.date(), actual.time(), num_personas, tipo_ocasion
            ):
                horarios.append(actual.strftime("%H:%M"))
            actual += timedelta(minutes=30)
        return {"disponible": bool(horarios), "horarios_sugeridos": horarios}

    def _generar_codigo_unico(self) -> str:
        """«RES-» + 4 caracteres; si el código ya existe (colisión) se sortea otro, con tope de intentos."""
        for _ in range(INTENTOS_CODIGO_RESERVA):
            codigo = generar_codigo_reserva()
            if not self._repositorio.existe_codigo(codigo):
                return codigo
        raise ErrorReglaReserva("No se pudo generar el código de la reserva. Inténtalo de nuevo.", 503)

    def _completar_con_perfil(self, datos: dict, perfil: dict | None) -> dict:
        """Un cliente registrado puede omitir nombre y contacto: se toman de su perfil."""
        perfil = perfil or {}
        completos = dict(datos)
        if not completos.get("cliente_nombre"):
            completos["cliente_nombre"] = perfil.get("nombre")
        if not completos.get("cliente_contacto"):
            completos["cliente_contacto"] = perfil.get("telefono")
        if not completos.get("cliente_nombre"):
            raise ErrorReglaReserva("Debe indicar su nombre.", 400, campo="cliente_nombre")
        contacto = completos.get("cliente_contacto") or ""
        if not 7 <= len(contacto) <= 20:
            raise ErrorReglaReserva(
                "Debe indicar un teléfono de contacto (7 a 20 caracteres).", 400, campo="cliente_contacto"
            )
        return completos

    def crear_reserva(
        self,
        datos: dict,
        usuario_id: int | None = None,
        perfil: dict | None = None,
        emitir_token: bool = False,
    ) -> dict:
        """Crea una reserva.

        Con `usuario_id` (cliente registrado, siempre tomado del JWT) la reserva queda a su
        nombre. Sin él es de un invitado y, si `emitir_token`, se genera un token de
        seguimiento que se devuelve una sola vez y del que solo se guarda el hash.
        """
        token = None
        if usuario_id is not None:
            datos = {**datos, "usuario_id": usuario_id}
        elif emitir_token:
            token = generar_token_reserva()
            datos = {**datos, "seguimiento_token_hash": hash_token_reserva(token)}
        sede_id = datos["sede_id"]
        validar_fecha_y_hora_futuras(datos["fecha"], datos["hora"], self._reloj())
        # Mantiene la selección y el alta bajo la misma UoW. El adaptador bloquea
        # las filas Mesa y Reserva con FOR UPDATE antes de evaluar los solapes.
        with self._repositorio.transaccion():
            self._validar_sede_activa(sede_id)
            if usuario_id is not None:
                if perfil is None:
                    perfil = self._repositorio.obtener_perfil_cliente(usuario_id)
                datos = self._completar_con_perfil(datos, perfil)
            validar_anticipacion_minima(
                datos["fecha"], datos["hora"], self._reloj(), self._anticipacion_min()
            )
            validar_horario_sede(datos["hora"], *self._horario_sede(sede_id))
            mesa = self.asignar_mesa_automatica(
                sede_id,
                datos["fecha"],
                datos["hora"],
                datos["num_personas"],
                datos["tipo_ocasion"],
                bloquear=True,
            )
            if mesa is None:
                raise ErrorReglaReserva(
                    "No hay mesas disponibles para el horario y tipo de ocasión seleccionados.",
                    409,
                    detalles=[{"lista_espera_disponible": True}],
                )
            creada = self._repositorio.crear_reserva(
                datos, mesa["id"], self._generar_codigo_unico()
            )
            # HU-38: si quien reserva tenía un aviso de la lista de espera, queda CONVERTIDA en esta misma
            # transacción. Orden de bloqueos: mesa (arriba) y luego la entrada.
            avisos = (
                self._conversion.marcar_convertida(
                    sede_id=sede_id,
                    fecha=datos["fecha"],
                    hora=datos["hora"],
                    usuario_id=usuario_id,
                    contacto=datos.get("cliente_contacto"),
                    bloqueo_min=self._bloqueo_horas() * 60,
                )
                if self._conversion is not None
                else []
            )
        for aviso in avisos:
            self._publicar(aviso["evento"], aviso["datos"])
        self._publicar(
            "reserva_creada",
            {
                "reserva_id": creada["id"],
                "sede_id": datos["sede_id"],
                "usuario_id": datos.get("usuario_id"),
                "estado": creada["estado"],
                "fecha": creada["fecha"],
                "hora": creada["hora"],
                "mesa_numero": (creada.get("mesa") or {}).get("numero"),
            },
        )
        if token is not None:
            creada = {**creada, "token_seguimiento": token}
        return creada

    def listar_reservas(
        self,
        fecha: date | None = None,
        estado: str | None = None,
        sede_id: int | None = None,
    ) -> list[dict]:
        return self._repositorio.listar_reservas(fecha, estado, sede_id)

    def listar_agenda(
        self,
        sede_id: int | None,
        *,
        desde: date | None = None,
        hasta: date | None = None,
        anteriores: bool = False,
        estado: str | None = None,
        busqueda: str | None = None,
        paginacion: Paginacion,
    ) -> dict:
        """
        Agenda de reservas de una sede (RF-RES-08): por defecto desde hoy en adelante, de la fecha y hora más próximas a las
        más lejanas; `anteriores` lista las pasadas, la más reciente primero. Ordena y pagina en el servidor.
        """
        if estado and estado not in TRANSICIONES_VALIDAS:
            raise ErrorReglaReserva("El estado no es válido.", 422, campo="estado")
        if desde and hasta and desde > hasta:
            raise ErrorReglaReserva("La fecha «desde» no puede ser posterior a «hasta».", 422, campo="desde")
        hoy = self._reloj().date()
        if anteriores:
            ayer = hoy - timedelta(days=1)
            hasta = min(hasta, ayer) if hasta else ayer
        elif desde is None and hasta is None:
            desde = hoy
        total, items = self._repositorio.listar_agenda(
            sede_id, desde, hasta, anteriores, estado, (busqueda or "").strip() or None,
            paginacion.desplazamiento, paginacion.page_size,
        )
        return pagina_de(items, total, paginacion)

    def obtener_reserva(self, reserva_id: int, sede_id: int | None = None) -> dict:
        reserva = self._repositorio.obtener_reserva(reserva_id, sede_id)
        if reserva is None:
            raise ErrorReglaReserva("Reserva no encontrada.", 404)
        return reserva

    def actualizar_estado_reserva(
        self, reserva_id: int, nuevo_estado: str, sede_id: int | None = None
    ) -> dict:
        reserva = self.obtener_reserva(reserva_id, sede_id)
        if nuevo_estado == "asistio":
            return self.marcar_asistio(reserva_id, sede_id)
        if not puede_transicionar(reserva["estado"], nuevo_estado):
            raise ErrorReglaReserva(
                f"Transición de estado inválida: {reserva['estado']} → {nuevo_estado}.", 422
            )
        resultado = self._repositorio.actualizar_estado_reserva(
            reserva_id, nuevo_estado, sede_id
        )
        if resultado is None:
            raise ErrorReglaReserva("Reserva no encontrada.", 404)
        if nuevo_estado == "cancelada":
            self._avisar("reserva_cancelada", reserva_id, motivo="personal")
        return {"id": resultado["id"], "estado": resultado["estado"]}

    def _reserva_accesible(self, codigo: str, credencial: CredencialReserva | None) -> dict:
        """Reserva si el código existe y la credencial es del dueño; si no, el mismo 404 siempre."""
        reserva = self._repositorio.obtener_reserva_por_codigo(codigo)
        if reserva is None or not autoriza_acceso(reserva, credencial):
            raise error_reserva_no_encontrada()
        return reserva

    def consultar_reserva(self, codigo: str, credencial: CredencialReserva | None) -> dict:
        """Consulta de la reserva por su dueño (registrado o invitado con token)."""
        return vista_publica(self._reserva_accesible(codigo, credencial))

    def cancelar_reserva(self, codigo: str, credencial: CredencialReserva | None) -> None:
        """Cancelación por el dueño de la reserva (HU-37)."""
        reserva = self._reserva_accesible(codigo, credencial)
        validar_cancelacion(reserva, self._reloj(), self._cancelacion_min_horas())
        self._repositorio.actualizar_estado_reserva(reserva["id"], "cancelada")
        self._avisar("reserva_cancelada", reserva["id"], motivo="cliente")

    def cancelar_reserva_por_codigo(
        self, codigo_confirmacion: str, credencial: CredencialReserva | None = None
    ) -> None:
        """Cancelación por código (D1-A).

        Las reservas anteriores a Clean 6.73 (sin dueño ni token) se siguen cancelando solo con
        su código. Las nuevas exigen el token del invitado o el JWT del dueño; sin credencial
        válida el rechazo es el mismo 404 que un código inexistente.
        """
        reserva = self._repositorio.obtener_reserva_por_codigo(codigo_confirmacion)
        if reserva is None:
            raise error_reserva_no_encontrada()
        if tiene_dueno(reserva) and not autoriza_acceso(reserva, credencial):
            raise error_reserva_no_encontrada()
        validar_cancelacion(reserva, self._reloj(), self._cancelacion_min_horas())
        self._repositorio.actualizar_estado_reserva(reserva["id"], "cancelada")
        self._avisar("reserva_cancelada", reserva["id"], motivo="cliente")

    def listar_mis_reservas(self, usuario_id: int, pagina: int = 1, por_pagina: int = 10) -> dict:
        """Reservas del cliente registrado, de la más reciente a la más antigua."""
        total, filas = self._repositorio.listar_reservas_de_usuario(usuario_id, pagina, por_pagina)
        return {
            "reservas": [vista_publica(fila) for fila in filas],
            "pagina": pagina,
            "por_pagina": por_pagina,
            "total": total,
        }

    def marcar_asistio(self, reserva_id: int, sede_id: int | None = None) -> dict:
        """HU-39 CA2: el cliente llegó; la mesa pasa a Ocupada."""
        reserva = self.obtener_reserva(reserva_id, sede_id)
        if not puede_transicionar(reserva["estado"], "asistio"):
            raise ErrorReglaReserva(
                f"Transición de estado inválida: {reserva['estado']} → asistio.", 422
            )
        validar_marca_de_llegada(
            {"fecha": date.fromisoformat(reserva["fecha"])}, self._reloj()
        )
        mesa = self._repositorio.obtener_mesa(reserva["mesa_id"])
        if mesa is not None and mesa.get("estado") == "OCUPADA":
            raise ErrorReglaReserva(
                "La mesa de la reserva está ocupada; asigne otra mesa libre al cliente (RN-22).",
                409,
            )
        resultado = self._repositorio.marcar_asistio(reserva_id, sede_id)
        if resultado is None:
            raise ErrorReglaReserva("Reserva no encontrada.", 404)
        self._publicar(
            "mesa_estado_cambiado",
            {
                "sede_id": resultado["sede_id"],
                "mesa_id": resultado["mesa_id"],
                "numero": resultado["mesa_numero"],
                "estado": "OCUPADA",
            },
        )
        self._avisar("reserva_asistio", reserva_id)
        return {"id": resultado["id"], "estado": resultado["estado"]}

    def marcar_no_show(self, reserva_id: int, sede_id: int | None = None) -> dict:
        """HU-39 CA2: el cliente no llegó; la reserva se cancela y su mesa queda libre."""
        reserva = self.obtener_reserva(reserva_id, sede_id)
        if reserva["estado"] not in ("pendiente", "confirmada"):
            raise ErrorReglaReserva(
                f"Transición de estado inválida: {reserva['estado']} → cancelada.", 422
            )
        validar_marca_de_llegada(
            {"fecha": date.fromisoformat(reserva["fecha"])}, self._reloj()
        )
        resultado = self._repositorio.actualizar_estado_reserva(reserva_id, "cancelada", sede_id)
        if resultado is None:
            raise ErrorReglaReserva("Reserva no encontrada.", 404)
        self._avisar("reserva_cancelada", reserva_id, motivo="no_show")
        return {"id": resultado["id"], "estado": resultado["estado"]}

    def cancelar_no_show_vencidas(self) -> int:
        """HU-39 CA3: cancela las reservas sin llegada pasada la tolerancia."""
        ahora = self._reloj()
        tolerancia = self._tolerancia_min()
        vencidas = [
            reserva["id"]
            for reserva in self._repositorio.listar_sin_llegada(ahora.date())
            if sin_llegada_vencida(reserva, ahora, tolerancia)
        ]
        cancelada = self._repositorio.cancelar_no_show(vencidas)
        if cancelada:
            for reserva_id in vencidas:
                self._avisar("reserva_cancelada", reserva_id, motivo="no_show")
        return cancelada

    def hora_fin_de(self, fecha: date, hora: time) -> datetime:
        return hora_fin(fecha, hora, self._duracion_min())
