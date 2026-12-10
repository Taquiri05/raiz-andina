"""Casos de uso de Fidelización (HU-41, HU-42, HU-43).

Los puntos se acreditan solo por eventos publicados después del commit de otros
módulos; este módulo no depende de Pedidos ni de Atención en mesa. Cada
operación usa una única unidad de trabajo y es idempotente: el libro de
movimientos tiene UNIQUE(pedido_id, tipo), de modo que un evento repetido o
concurrente no suma ni revierte dos veces (RN-08, ESC-13).
"""
import secrets
from datetime import timedelta
from decimal import Decimal
from typing import Any

from app.core.application import Clock
from app.core.domain.codigos import ALFABETO_CODIGO
from app.core.domain.tiempo import a_columna
from app.modules.fidelizacion.domain.reglas import (
    ETIQUETA_NIVEL,
    NIVELES,
    Configuracion,
    ErrorFidelizacion,
    evento_nivel_cambiado,
    evento_puntos_acreditados,
    multiplicador_de,
    nivel_para,
    progreso_de_nivel,
    puntos_a_acreditar,
    rango,
    validar_canje,
    validar_niveles,
    validar_cupon,
    vencimiento,
)

from .ports import FidelizacionUnitOfWork, FidelizacionUowFactory

TIPOS_DESCUENTO = ("MONTO", "PORCENTAJE")


def _iso(valor):
    return valor.isoformat() if valor else None


def _cupon_json(cupon: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": cupon["id"],
        "codigo": cupon["codigo"],
        "estado": cupon["estado"],
        "vence_at": _iso(cupon["vence_at"]),
        "nombre": cupon.get("nombre"),
        "tipo_descuento": cupon.get("tipo_descuento"),
        "valor": float(cupon["valor"]) if cupon.get("valor") is not None else None,
        "monto_minimo_pedido": (
            float(cupon["monto_minimo_pedido"]) if cupon.get("monto_minimo_pedido") is not None else None
        ),
    }


def _item_json(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": item["id"],
        "nombre": item["nombre"],
        "puntos_requeridos": item["puntos_requeridos"],
        "tipo_descuento": item["tipo_descuento"],
        "valor": float(item["valor"]),
        "monto_minimo_pedido": float(item["monto_minimo_pedido"]),
        "vigencia_dias": item["vigencia_dias"],
        "nivel_minimo": item["nivel_minimo"],
        "activo": item["activo"],
    }


def validar_item_catalogo(datos: dict[str, Any], *, parcial: bool = False) -> dict[str, Any]:
    """HU-43 CA1: reglas del catálogo, también aplicadas aquí además del CHECK de la BD."""
    limpio: dict[str, Any] = {}
    if "nombre" in datos or not parcial:
        nombre = str(datos.get("nombre", "")).strip()
        if not 2 <= len(nombre) <= 80:
            raise ErrorFidelizacion("El nombre debe tener entre 2 y 80 caracteres.", 400, campo="nombre")
        limpio["nombre"] = nombre
    if "puntos_requeridos" in datos or not parcial:
        if int(datos.get("puntos_requeridos") or 0) <= 0:
            raise ErrorFidelizacion("Los puntos requeridos deben ser mayores que cero.", 400, campo="puntos_requeridos")
        limpio["puntos_requeridos"] = int(datos["puntos_requeridos"])
    if "tipo_descuento" in datos or not parcial:
        if datos.get("tipo_descuento") not in TIPOS_DESCUENTO:
            raise ErrorFidelizacion("El tipo de descuento debe ser MONTO o PORCENTAJE.", 400, campo="tipo_descuento")
        limpio["tipo_descuento"] = datos["tipo_descuento"]
    if "valor" in datos or not parcial:
        valor = Decimal(str(datos.get("valor", 0)))
        if valor <= 0:
            raise ErrorFidelizacion("El valor del descuento debe ser mayor que cero.", 400, campo="valor")
        limpio["valor"] = valor
    if "monto_minimo_pedido" in datos:
        minimo = Decimal(str(datos["monto_minimo_pedido"]))
        if minimo < 0:
            raise ErrorFidelizacion("El monto mínimo no puede ser negativo.", 400, campo="monto_minimo_pedido")
        limpio["monto_minimo_pedido"] = minimo
    elif not parcial:
        limpio["monto_minimo_pedido"] = Decimal("0")
    if "vigencia_dias" in datos or not parcial:
        if int(datos.get("vigencia_dias") or 0) <= 0:
            raise ErrorFidelizacion("La vigencia debe ser de al menos un día.", 400, campo="vigencia_dias")
        limpio["vigencia_dias"] = int(datos["vigencia_dias"])
    if "nivel_minimo" in datos:
        if datos["nivel_minimo"] not in NIVELES:
            raise ErrorFidelizacion("Nivel mínimo inválido.", 400, campo="nivel_minimo")
        limpio["nivel_minimo"] = datos["nivel_minimo"]
    elif not parcial:
        limpio["nivel_minimo"] = "BRONCE"
    if "activo" in datos:
        limpio["activo"] = bool(datos["activo"])
    return limpio


class ServicioFidelizacion:
    """Orquesta puntos, niveles, cupones y catálogo."""

    def __init__(self, uow_factory: FidelizacionUowFactory, clock: Clock, auditar=None) -> None:
        self._uow_factory = uow_factory
        self._clock = clock
        self._auditar = auditar or (lambda *args, **kwargs: None)

    def _ahora(self):
        return a_columna(self._clock.now())

    @staticmethod
    def _config(uow: FidelizacionUnitOfWork) -> Configuracion:
        return Configuracion.desde_parametros(uow.parametros.todos())

    # ------------------------------------------------------------ consultas
    def mi_cuenta(self, usuario_id: int) -> dict[str, Any]:
        """HU-41 CA2: saldo, nivel, multiplicador y avance al siguiente nivel."""
        with self._uow_factory() as uow:
            config = self._config(uow)
            cuenta = uow.cuentas.lectura(usuario_id) or {
                "saldo_puntos": 0, "puntos_12_meses": 0, "nivel": "BRONCE", "nivel_actualizado_at": None,
            }
            nivel = nivel_para(cuenta["puntos_12_meses"], config)
            if nivel != cuenta["nivel"]:
                # Coherencia con los umbrales vigentes: se corrige y se persiste.
                ahora = self._ahora()
                bloqueada = uow.cuentas.obtener_o_crear(usuario_id, ahora)
                nivel = nivel_para(bloqueada["puntos_12_meses"], config)
                if nivel != bloqueada["nivel"]:
                    uow.cuentas.guardar(
                        usuario_id, bloqueada["saldo_puntos"], bloqueada["puntos_12_meses"], nivel, ahora
                    )
                    uow.events.add(evento_nivel_cambiado(usuario_id, bloqueada["nivel"], nivel))
                    uow.commit()
                    cuenta = uow.cuentas.lectura(usuario_id)
            return {
                "saldo_puntos": cuenta["saldo_puntos"],
                "puntos_12_meses": cuenta["puntos_12_meses"],
                "nivel": nivel,
                "nivel_etiqueta": ETIQUETA_NIVEL[nivel],
                "multiplicador": float(multiplicador_de(nivel, config)),
                "nivel_actualizado_at": _iso(cuenta["nivel_actualizado_at"]),
                **progreso_de_nivel(cuenta["puntos_12_meses"], nivel, config),
                "niveles": [
                    {"nivel": "BRONCE", "desde": 0, "multiplicador": 1.0},
                    {"nivel": "PLATA", "desde": config.nivel_plata_min,
                     "multiplicador": float(config.multiplicador_plata)},
                    {"nivel": "ORO", "desde": config.nivel_oro_min,
                     "multiplicador": float(config.multiplicador_oro)},
                ],
            }

    def movimientos(self, usuario_id: int, pagina: int = 1, por_pagina: int = 10) -> dict[str, Any]:
        pagina, por_pagina = max(pagina, 1), min(max(por_pagina, 1), 50)
        with self._uow_factory() as uow:
            resultado = uow.movimientos.listar(usuario_id, pagina, por_pagina)
            return {
                **resultado,
                "items": [
                    {**m, "created_at": _iso(m["created_at"])} for m in resultado["items"]
                ],
            }

    def catalogo_para_cliente(self, usuario_id: int) -> list[dict[str, Any]]:
        """Cupones activos con la razón por la que un cliente aún no puede canjearlos."""
        with self._uow_factory() as uow:
            cuenta = uow.cuentas.lectura(usuario_id) or {"saldo_puntos": 0, "nivel": "BRONCE"}
            resultado = []
            for item in uow.catalogo.listar(solo_activos=True):
                try:
                    validar_canje(saldo=cuenta["saldo_puntos"], nivel=cuenta["nivel"], item=item)
                    motivo = None
                except ErrorFidelizacion as error:
                    motivo = error.mensaje
                resultado.append({**_item_json(item), "canjeable": motivo is None, "motivo": motivo})
            return resultado

    def cupones(self, usuario_id: int, estado: str | None = None) -> list[dict[str, Any]]:
        if estado not in (None, "DISPONIBLE", "USADO", "VENCIDO"):
            raise ErrorFidelizacion("Estado de cupón inválido.", 400, campo="estado")
        ahora = self._ahora()
        with self._uow_factory() as uow:
            cupones = []
            for cupon in uow.cupones.listar(usuario_id, None):
                # Un cupón que ya venció se muestra como VENCIDO aunque la tarea diaria no haya corrido.
                if cupon["estado"] == "DISPONIBLE" and cupon["vence_at"] <= ahora:
                    cupon = {**cupon, "estado": "VENCIDO"}
                if estado is None or cupon["estado"] == estado:
                    cupones.append(_cupon_json(cupon))
            return cupones

    def validar_cupon(self, usuario_id: int, codigo: str, subtotal: Decimal) -> dict[str, Any]:
        """Vista previa del descuento para el checkout (HU-42 CA2); no consume el cupón."""
        ahora = self._ahora()
        with self._uow_factory() as uow:
            cupon = uow.cupones.por_codigo(codigo.strip().upper())
            descuento = validar_cupon(cupon, usuario_id=usuario_id, subtotal=Decimal(str(subtotal)), ahora=ahora)
            return {"valido": True, "descuento": float(descuento), "cupon": _cupon_json(cupon)}

    # ---------------------------------------------------------------- canje
    def canjear(self, usuario_id: int, catalogo_id: int) -> dict[str, Any]:
        """HU-42 CA1: descuenta los puntos y entrega un cupón con vencimiento."""
        ahora = self._ahora()
        with self._uow_factory() as uow:
            item = uow.catalogo.obtener(catalogo_id)
            if item is None:
                raise ErrorFidelizacion("Cupón del catálogo no encontrado.", 404, campo="catalogo_id")
            cuenta = uow.cuentas.obtener_o_crear(usuario_id, ahora)
            validar_canje(saldo=cuenta["saldo_puntos"], nivel=cuenta["nivel"], item=item)
            codigo = self._codigo_unico(uow)
            cupon = uow.cupones.crear(
                usuario_id, catalogo_id, codigo, vencimiento(ahora, item["vigencia_dias"]), ahora
            )
            uow.movimientos.registrar_si_nuevo(
                usuario_id, "CANJEADO", -item["puntos_requeridos"], ahora,
                cupon_id=cupon["id"], descripcion=f"Canje: {item['nombre']}",
            )
            saldo = cuenta["saldo_puntos"] - item["puntos_requeridos"]
            uow.cuentas.guardar(usuario_id, saldo, cuenta["puntos_12_meses"], cuenta["nivel"], None)
            uow.commit()
        return {"cupon": _cupon_json({**cupon, "nombre": item["nombre"], "tipo_descuento": item["tipo_descuento"],
                                      "valor": item["valor"], "monto_minimo_pedido": item["monto_minimo_pedido"]}),
                "saldo_puntos": saldo}

    @staticmethod
    def _codigo_unico(uow: FidelizacionUnitOfWork) -> str:
        while True:
            codigo = "CP" + "".join(secrets.choice(ALFABETO_CODIGO) for _ in range(8))
            if not uow.cupones.existe_codigo(codigo):
                return codigo

    # ------------------------------------------------- acreditar / revertir
    def _acreditar(self, uow: FidelizacionUnitOfWork, pedido: dict[str, Any], usuario_id: int, ahora) -> int:
        config = self._config(uow)
        cuenta = uow.cuentas.obtener_o_crear(usuario_id, ahora)
        puntos = puntos_a_acreditar(pedido["total"], cuenta["nivel"], config)
        if puntos <= 0:
            return 0
        if not uow.movimientos.registrar_si_nuevo(
            usuario_id, "GANADO", puntos, ahora, pedido_id=pedido["id"],
            descripcion=f"Pedido {pedido.get('codigo') or pedido['id']}",
        ):
            return 0  # ya acreditado: evento repetido o concurrente
        saldo = cuenta["saldo_puntos"] + puntos
        puntos_12 = cuenta["puntos_12_meses"] + puntos
        nivel = cuenta["nivel"]
        calculado = nivel_para(puntos_12, config)
        cambio = None
        if rango(calculado) > rango(nivel):
            cambio, nivel = ahora, calculado
        uow.cuentas.guardar(usuario_id, saldo, puntos_12, nivel, cambio)
        uow.events.add(evento_puntos_acreditados(usuario_id, puntos, saldo, pedido["id"]))
        if cambio:
            uow.events.add(evento_nivel_cambiado(usuario_id, cuenta["nivel"], nivel))
        return puntos

    def acreditar_pedido_entregado(self, pedido_id: int) -> dict[str, Any]:
        """HU-41 CA1: al pasar a Entregado un pedido en línea de un cliente registrado."""
        ahora = self._ahora()
        with self._uow_factory() as uow:
            pedido = uow.pedidos.obtener_para_puntos(pedido_id)
            if (
                pedido is None
                or pedido["rol_titular"] != "CLIENTE"  # El titular del pedido puede ser un empleado.
                or pedido["modalidad"] == "EN_MESA"  # en mesa se acredita al cerrar la cuenta
                or pedido["estado"] != "ENTREGADO"
                or pedido["estado_pago"] != "CONFIRMADO"
            ):
                return {"acreditado": 0}
            puntos = self._acreditar(uow, pedido, pedido["usuario_id"], ahora)
            uow.commit()
        return {"acreditado": puntos}

    def acreditar_cuenta_cerrada(self, pedido_ids: list[int], usuario_id: int | None = None) -> dict[str, Any]:
        """HU-41 CA4, RN-23: pedidos en mesa de un cliente identificado, al cerrar la cuenta."""
        ahora = self._ahora()
        total = 0
        with self._uow_factory() as uow:
            for pedido_id in pedido_ids:
                pedido = uow.pedidos.obtener_para_puntos(pedido_id)
                beneficiario = (pedido or {}).get("usuario_id") or usuario_id
                if (
                    pedido is None or beneficiario is None
                    or pedido["modalidad"] != "EN_MESA"
                    or pedido["estado"] != "ENTREGADO"
                    or pedido["estado_pago"] != "CONFIRMADO"
                ):
                    continue
                total += self._acreditar(uow, pedido, beneficiario, ahora)
            uow.commit()
        return {"acreditado": total}

    def revertir_por_reembolso(self, pedido_id: int) -> dict[str, Any]:
        """RN-08: un pedido reembolsado revierte los puntos que otorgó (una sola vez)."""
        ahora = self._ahora()
        with self._uow_factory() as uow:
            ganado = uow.movimientos.obtener_de_pedido(pedido_id, "GANADO")
            if ganado is None:
                return {"revertido": 0}
            usuario_id = ganado["usuario_id"]
            cuenta = uow.cuentas.obtener_o_crear(usuario_id, ahora)
            if not uow.movimientos.registrar_si_nuevo(
                usuario_id, "REVERTIDO", -ganado["puntos"], ahora, pedido_id=pedido_id,
                descripcion="Reembolso del pedido",
            ):
                return {"revertido": 0}
            uow.cuentas.guardar(
                usuario_id,
                max(cuenta["saldo_puntos"] - ganado["puntos"], 0),
                max(cuenta["puntos_12_meses"] - ganado["puntos"], 0),
                cuenta["nivel"],
                None,
            )
            uow.commit()
        return {"revertido": ganado["puntos"]}

    def devolver_cupon_de_pedido(self, pedido_id: int) -> dict[str, Any]:
        """Un pedido cancelado antes de entregarse devuelve su cupón si sigue vigente."""
        ahora = self._ahora()
        with self._uow_factory() as uow:
            pedido = uow.pedidos.obtener_para_puntos(pedido_id)
            if pedido is None or pedido["cupon_id"] is None or pedido["estado"] != "CANCELADO":
                return {"devuelto": False}
            cupon = uow.cupones.por_id(pedido["cupon_id"])
            if cupon is None or cupon["estado"] != "USADO":
                return {"devuelto": False}
            vigente = cupon["vence_at"] > ahora
            uow.cupones.cambiar_estado(cupon["id"], "DISPONIBLE" if vigente else "VENCIDO")
            uow.pedidos.liberar_cupon(pedido_id)
            uow.commit()
        return {"devuelto": vigente}

    # ------------------------------------------------------ tarea diaria
    def _recalcular_cuentas(self, uow: FidelizacionUnitOfWork, config: Configuracion, ahora) -> int:
        """Reaplica los umbrales a todas las cuentas dentro de la unidad de trabajo dada.

        Devuelve cuántas cambiaron de nivel; `nivel_actualizado_at` solo se toca si cambió.
        """
        desde = ahora - timedelta(days=365)
        cambios = 0
        for usuario_id in uow.cuentas.ids():
            cuenta = uow.cuentas.obtener_o_crear(usuario_id, ahora)
            puntos_12 = max(uow.movimientos.puntos_netos_desde(usuario_id, desde), 0)
            nivel = nivel_para(puntos_12, config)
            if nivel != cuenta["nivel"]:
                cambios += 1
                uow.events.add(evento_nivel_cambiado(usuario_id, cuenta["nivel"], nivel))
                uow.cuentas.guardar(usuario_id, cuenta["saldo_puntos"], puntos_12, nivel, ahora)
            elif puntos_12 != cuenta["puntos_12_meses"]:
                uow.cuentas.guardar(usuario_id, cuenta["saldo_puntos"], puntos_12, nivel, None)
        return cambios

    def recalcular_niveles(self) -> dict[str, int]:
        """RN-09 (03:00): nivel según puntos de los últimos 12 meses; vence cupones."""
        ahora = self._ahora()
        with self._uow_factory() as uow:
            cambios = self._recalcular_cuentas(uow, self._config(uow), ahora)
            vencidos = uow.cupones.vencer_los_expirados(ahora)
            uow.commit()
        return {"niveles_cambiados": cambios, "cupones_vencidos": vencidos}

    # ----------------------------------------------------- catálogo (HU-43)
    def catalogo_admin(self) -> list[dict[str, Any]]:
        with self._uow_factory() as uow:
            return [_item_json(i) for i in uow.catalogo.listar(solo_activos=False)]

    def crear_item(self, datos: dict[str, Any], actor_id: int | None = None) -> dict[str, Any]:
        limpio = validar_item_catalogo(datos)
        limpio.setdefault("activo", True)
        self._validar_porcentaje(limpio)
        with self._uow_factory() as uow:
            item = uow.catalogo.crear(limpio)
            uow.commit()
        resultado = _item_json(item)
        self._auditar(actor_id, None, "CREAR", "catalogo_cupones", item["id"], None, resultado)
        return resultado

    def editar_item(self, catalogo_id: int, datos: dict[str, Any], actor_id: int | None = None) -> dict[str, Any]:
        limpio = validar_item_catalogo(datos, parcial=True)
        with self._uow_factory() as uow:
            actual = uow.catalogo.obtener(catalogo_id)
            if actual is None:
                raise ErrorFidelizacion("Cupón del catálogo no encontrado.", 404)
            self._validar_porcentaje({**actual, **limpio})
            item = uow.catalogo.actualizar(catalogo_id, limpio)
            uow.commit()
        resultado = _item_json(item)
        self._auditar(actor_id, None, "EDITAR", "catalogo_cupones", catalogo_id, _item_json(actual), resultado)
        return resultado

    def obtener_niveles(self) -> dict[str, Any]:
        with self._uow_factory() as uow:
            config = self._config(uow)
            return {
                "puntos_por_sol": float(config.puntos_por_sol),
                "nivel_plata_min": config.nivel_plata_min,
                "nivel_oro_min": config.nivel_oro_min,
                "multiplicador_plata": float(config.multiplicador_plata),
                "multiplicador_oro": float(config.multiplicador_oro),
            }

    def actualizar_niveles(self, datos: dict[str, Any], actor_id: int | None = None) -> dict[str, Any]:
        """HU-43 CA2: guarda umbrales y multiplicadores y reaplica el nivel a todas las cuentas
        en la misma transacción; la tarea de las 03:00 queda como respaldo."""
        antes = self.obtener_niveles()
        valores = validar_niveles({**{k: str(v) for k, v in antes.items()}, **datos})
        with self._uow_factory() as uow:
            uow.parametros.guardar(valores)
            config = Configuracion.desde_parametros({**uow.parametros.todos(), **valores})
            cuentas_cambiadas = self._recalcular_cuentas(uow, config, self._ahora())
            uow.commit()
        despues = self.obtener_niveles()
        self._auditar(
            actor_id, None, "EDITAR", "fidelizacion_niveles", None, antes,
            {**despues, "cuentas_cambiadas_de_nivel": cuentas_cambiadas},
        )
        return despues

    @staticmethod
    def _validar_porcentaje(item: dict[str, Any]) -> None:
        if item["tipo_descuento"] == "PORCENTAJE" and Decimal(str(item["valor"])) > 100:
            raise ErrorFidelizacion("Un porcentaje no puede superar 100.", 400, campo="valor")


class ReservarCupon:
    """Caso de uso que usa Pedidos (vía puerto) dentro de SU transacción.

    No abre ni confirma una unidad de trabajo: marca el cupón USADO con un
    UPDATE condicionado y deja que el commit de la creación del pedido lo
    confirme, o que su rollback lo deshaga (database.md, "Crear pedido").
    """

    def __init__(self, cupones, clock: Clock) -> None:
        self._cupones = cupones
        self._clock = clock

    def reservar(self, usuario_id: int, codigo: str, subtotal: Decimal) -> dict[str, Any]:
        ahora = a_columna(self._clock.now())
        cupon = self._cupones.por_codigo(str(codigo).strip().upper())
        descuento = validar_cupon(cupon, usuario_id=usuario_id, subtotal=Decimal(str(subtotal)), ahora=ahora)
        if not self._cupones.marcar_usado(cupon["id"]):
            raise ErrorFidelizacion("Ese cupón ya fue usado.", 409, campo="cupon_codigo")
        return {"cupon_id": cupon["id"], "descuento": descuento}
