"""Casos de uso de la lista de espera de reservas (HU-38, RF-RES-05, RF-NOT-04).

Orden global de bloqueos (sin ciclos posibles):
  * inscribir / procesar liberación / ciclo periódico:  sede -> entradas   (nunca bloquean mesas)
  * reservar (marcar CONVERTIDA):                       mesa -> entrada
  * salir de la lista:                                  solo la entrada
La fila de la sede es lo PRIMERO que toman inscribir y procesar: así toda lectura posterior
de la transacción ve lo que otra transacción confirmó mientras esperaba el bloqueo.
"""
import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta, time

from app.core.domain.tiempo import ahora_columna

from app.modules.lista_espera.domain import reglas as r

from .ports import ConsultaReservas, RepositorioListaEspera

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class CredencialEntrada:
    """Quién pide: el dueño registrado (JWT) o el invitado con su token."""

    usuario_id: int | None = None
    token: str | None = None


def _autoriza(entrada: dict, credencial: CredencialEntrada | None) -> bool:
    if credencial is None:
        return False
    if entrada["usuario_id"] is not None:
        return credencial.usuario_id == entrada["usuario_id"]
    return r.token_valido(credencial.token, entrada["token_hash"])


class ServicioListaEspera:
    def __init__(
        self,
        repositorio: RepositorioListaEspera,
        reservas: ConsultaReservas,
        reloj=ahora_columna,
        publicar=None,
    ) -> None:
        self._repo = repositorio
        self._reservas = reservas
        self._reloj = reloj
        self._publicar = publicar or (lambda evento, datos: None)

    # --- parámetros (siempre desde la base, sin caché) ---------------------------------------------

    def _ventana_min(self) -> int:
        return r.parametro_entero(
            self._repo.obtener_parametro("lista_espera_ventana_min", str(r.VENTANA_MIN_DEFECTO)),
            r.VENTANA_MIN_DEFECTO,
        )

    def _max_activas(self) -> int:
        return r.parametro_entero(
            self._repo.obtener_parametro("lista_espera_max_activas", str(r.MAX_ACTIVAS_DEFECTO)),
            r.MAX_ACTIVAS_DEFECTO,
        )

    # --- vistas y avisos -----------------------------------------------------------------------------

    def _vista(self, entrada: dict, posicion: int | None, ventana_min: int) -> dict:
        vence = None
        if entrada["estado"] == r.NOTIFICADO and entrada["notificado_at"] is not None:
            vence = (entrada["notificado_at"] + timedelta(minutes=ventana_min)).isoformat()
        return {
            "id": entrada["id"],
            "sede_id": entrada["sede_id"],
            "fecha": entrada["fecha"].isoformat(),
            "hora": str(entrada["hora"]),
            "num_personas": entrada["num_personas"],
            "tipo_ocasion": entrada["tipo_ocasion"],
            "estado": entrada["estado"],
            "posicion": posicion,
            "notificado_at": entrada["notificado_at"].isoformat() if entrada["notificado_at"] else None,
            "vence_at": vence,
            "created_at": entrada["created_at"].isoformat(),
        }

    def _aviso(self, entrada: dict, estado: str) -> dict:
        """Evento interno; el tiempo real solo reenvía {id, estado, sede_id, fecha, hora}."""
        return {
            "evento": "lista_espera_actualizada",
            "datos": {
                "id": entrada["id"],
                "estado": estado,
                "sede_id": entrada["sede_id"],
                "fecha": entrada["fecha"].isoformat(),
                "hora": entrada["hora"].strftime("%H:%M"),
            },
        }

    def _publicar_avisos(self, avisos: list[dict]) -> None:
        for aviso in avisos:
            self._publicar(aviso["evento"], aviso["datos"])

    # --- inscribir ---------------------------------------------------------------------------------------

    def inscribir(self, datos: dict, usuario_id: int | None = None) -> dict:
        """Anota a una persona. Con `usuario_id` (JWT) es el dueño; sin él es un invitado con token."""
        sede_id = datos["sede_id"]
        token = None
        with self._repo.transaccion():
            # Primer bloqueo de la transacción (ver el docstring del módulo).
            sede = self._repo.obtener_sede(sede_id, bloquear=True)
            if sede is None:
                raise r.sede_no_encontrada()
            if not sede["activa"]:
                raise r.sede_inactiva()
            self._reservas.validar_horario(sede_id, datos["hora"])
            self._reservas.validar_anticipacion(datos["fecha"], datos["hora"])

            nombre, contacto, token_hash = None, None, None
            if usuario_id is not None:
                perfil = self._repo.obtener_perfil(usuario_id) or {}
                nombre = datos.get("cliente_nombre") or perfil.get("nombre")
                contacto = r.normalizar_contacto(datos.get("cliente_contacto") or perfil.get("telefono"))
            else:
                nombre = datos["cliente_nombre"]
                contacto = r.normalizar_contacto(datos["cliente_contacto"])
                token = r.generar_token()
                token_hash = r.hash_token(token)

            if self._reservas.contar_mesas_disponibles(
                sede_id, datos["fecha"], datos["hora"], datos["num_personas"], datos["tipo_ocasion"]
            ) > 0:
                raise r.hay_disponibilidad()
            if not self._reservas.existe_mesa_adecuada(
                sede_id, datos["num_personas"], datos["tipo_ocasion"]
            ):
                raise r.sin_mesa_adecuada()

            identidad_contacto = None if usuario_id is not None else contacto
            if self._repo.existe_duplicada(
                usuario_id, identidad_contacto, sede_id, datos["fecha"], datos["hora"]
            ):
                raise r.duplicada()
            maximo = self._max_activas()
            if self._repo.contar_activas(usuario_id, identidad_contacto) >= maximo:
                raise r.limite_alcanzado(maximo)

            creada = self._repo.crear(
                {
                    "sede_id": sede_id,
                    "usuario_id": usuario_id,
                    "cliente_nombre": nombre,
                    "cliente_contacto": contacto,
                    "token_hash": token_hash,
                    "fecha": datos["fecha"],
                    "hora": datos["hora"],
                    "num_personas": datos["num_personas"],
                    "tipo_ocasion": datos["tipo_ocasion"],
                }
            )
            ventana = self._ventana_min()
            esperando = self._repo.listar(sede_id, datos["fecha"], r.ESPERANDO)
            posicion = r.posicion_en_cola(creada, esperando, self._reservas.bloqueo_minutos())
            vista = self._vista(creada, posicion, ventana)
        if token is not None:
            vista = {**vista, "token_seguimiento": token}
        return vista

    # --- consultas del dueño -----------------------------------------------------------------------------

    def obtener(self, entrada_id: int, credencial: CredencialEntrada | None) -> dict:
        with self._repo.transaccion():
            entrada = self._repo.obtener(entrada_id)
            if entrada is None or not _autoriza(entrada, credencial):
                raise r.no_encontrada()
            esperando = self._repo.listar(entrada["sede_id"], entrada["fecha"], r.ESPERANDO)
            posicion = r.posicion_en_cola(entrada, esperando, self._reservas.bloqueo_minutos())
            return self._vista(entrada, posicion, self._ventana_min())

    def listar_mias(self, usuario_id: int) -> list[dict]:
        with self._repo.transaccion():
            ventana = self._ventana_min()
            bloqueo = self._reservas.bloqueo_minutos()
            vistas = []
            for entrada in self._repo.listar_activas_de_usuario(usuario_id):
                esperando = self._repo.listar(entrada["sede_id"], entrada["fecha"], r.ESPERANDO)
                vistas.append(self._vista(entrada, r.posicion_en_cola(entrada, esperando, bloqueo), ventana))
            return vistas

    def cancelar(self, entrada_id: int, credencial: CredencialEntrada | None) -> dict:
        """El dueño sale de la lista (solo desde ESPERANDO o NOTIFICADO)."""
        with self._repo.transaccion():
            entrada = self._repo.obtener(entrada_id, bloquear=True)
            if entrada is None or not _autoriza(entrada, credencial):
                raise r.no_encontrada()
            if entrada["estado"] not in r.ESTADOS_ACTIVOS:
                raise r.ErrorListaEspera(
                    "Esta entrada ya no está activa en la lista de espera.", 422, "ESTADO_NO_CANCELABLE"
                )
            estaba_notificada = entrada["estado"] == r.NOTIFICADO
            self._repo.cambiar_estado(entrada_id, r.CANCELADA)
        self._publicar_avisos([self._aviso(entrada, r.CANCELADA)])
        if estaba_notificada:  # su mesa avisada queda libre para la siguiente persona
            self._procesar_aislado(entrada["sede_id"], entrada["fecha"])
        return {"id": entrada_id, "estado": r.CANCELADA}

    # --- liberación ---------------------------------------------------------------------------------------

    def _procesar_aislado(self, sede_id: int, fecha: date | None) -> None:
        try:
            self.procesar_liberacion(sede_id, fecha)
        except Exception:  # noqa: BLE001 - lo que originó el aviso ya se confirmó
            logger.exception("Falló procesar_liberacion(sede=%s, fecha=%s)", sede_id, fecha)

    def procesar_liberacion(self, sede_id: int, fecha: date | None = None) -> int:
        """Avisa, en orden FIFO, a tantas entradas como mesas libres haya. `fecha` None = todas las vigentes."""
        with self._repo.transaccion():
            if self._repo.obtener_sede(sede_id, bloquear=True) is None:
                return 0
            avisos = self._procesar_en_transaccion(sede_id, fecha)
        self._publicar_avisos(avisos)
        return len(avisos)

    def _procesar_en_transaccion(self, sede_id: int, fecha: date | None) -> list[dict]:
        """Con el bloqueo de la sede ya tomado. No toma ningún bloqueo sobre mesas."""
        ahora = self._reloj()
        ventana = self._ventana_min()
        bloqueo = self._reservas.bloqueo_minutos()
        anticipacion = self._reservas.anticipacion_minutos()
        fechas = [fecha] if fecha else self._repo.fechas_con_esperando(sede_id, ahora.date())
        avisos: list[dict] = []
        for dia in fechas:
            esperando = r.ordenar_fifo(self._repo.listar(sede_id, dia, r.ESPERANDO, bloquear=True))
            notificadas = list(self._repo.listar(sede_id, dia, r.NOTIFICADO, bloquear=True))
            for entrada in esperando:
                if r.anticipacion_vencida(entrada["fecha"], entrada["hora"], ahora, anticipacion):
                    continue  # ya no admite reserva; el ciclo periódico la expira
                libres = self._reservas.contar_mesas_disponibles(
                    sede_id, entrada["fecha"], entrada["hora"], entrada["num_personas"], entrada["tipo_ocasion"]
                )
                compiten = r.contar_vigentes_solapadas(entrada, notificadas, ahora, ventana, bloqueo)
                if not r.puede_notificar(libres, compiten):
                    continue
                self._repo.cambiar_estado(entrada["id"], r.NOTIFICADO, notificado_at=ahora)
                # Se recalcula la invariante con ella incluida antes de evaluar la siguiente.
                notificadas.append({**entrada, "estado": r.NOTIFICADO, "notificado_at": ahora})
                avisos.append(self._aviso(entrada, r.NOTIFICADO))
        return avisos

    # --- tarea periódica ------------------------------------------------------------------------------------

    def ejecutar_ciclo(self) -> dict:
        """Cada 60 s: expira, y procesa toda (sede, fecha) con ESPERANDO (red de seguridad). Idempotente."""
        resumen = {"expiradas": 0, "notificadas": 0}
        for sede_id in self._repo.sedes_con_entradas_activas():
            try:
                with self._repo.transaccion():
                    if self._repo.obtener_sede(sede_id, bloquear=True) is None:
                        continue
                    avisos, expiradas = self._expirar_en_transaccion(sede_id)
                    avisos += self._procesar_en_transaccion(sede_id, None)
                resumen["expiradas"] += expiradas
                resumen["notificadas"] += sum(1 for a in avisos if a["datos"]["estado"] == r.NOTIFICADO)
                self._publicar_avisos(avisos)
            except Exception:  # noqa: BLE001 - una sede con error no frena a las demás
                logger.exception("Falló el ciclo de lista de espera de la sede %s", sede_id)
        return resumen

    def _expirar_en_transaccion(self, sede_id: int) -> tuple[list[dict], int]:
        ahora = self._reloj()
        ventana = self._ventana_min()
        anticipacion = self._reservas.anticipacion_minutos()
        avisos: list[dict] = []
        for entrada in self._repo.listar_vencidas(sede_id):
            if entrada["estado"] == r.NOTIFICADO and not r.notificacion_vigente(
                entrada["notificado_at"], ahora, ventana
            ):
                self._repo.cambiar_estado(entrada["id"], r.EXPIRADA)
                avisos.append(self._aviso(entrada, r.EXPIRADA))
            elif entrada["estado"] == r.ESPERANDO and r.anticipacion_vencida(
                entrada["fecha"], entrada["hora"], ahora, anticipacion
            ):
                self._repo.cambiar_estado(entrada["id"], r.EXPIRADA)
                avisos.append(self._aviso(entrada, r.EXPIRADA))
        return avisos, len(avisos)

    # --- conversión (llamada desde Reservas, en su transacción) --------------------------------------------

    def convertir_en_transaccion(
        self,
        *,
        sede_id: int,
        fecha: date,
        hora: time,
        usuario_id: int | None,
        contacto: str | None,
        bloqueo_min: int,
    ) -> list[dict]:
        """Marca CONVERTIDA la entrada NOTIFICADO de quien acaba de reservar.

        Criterio: misma identidad (usuario_id; o, para un invitado, el mismo contacto normalizado),
        misma sede y fecha, y la reserva se solapa con la franja de la entrada. Sin transacción propia.
        """
        identidad_contacto = None if usuario_id is not None else r.normalizar_contacto(contacto)
        if usuario_id is None and not identidad_contacto:
            return []
        avisos = []
        for entrada in self._repo.listar_notificadas_de_identidad(sede_id, fecha, usuario_id, identidad_contacto):
            if r.franjas_se_solapan(fecha, hora, entrada["fecha"], entrada["hora"], bloqueo_min):
                self._repo.cambiar_estado(entrada["id"], r.CONVERTIDA)
                avisos.append(self._aviso(entrada, r.CONVERTIDA))
        return avisos
