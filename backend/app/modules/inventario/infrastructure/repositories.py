"""Repositorios SQLAlchemy de Inventario.

Las mutaciones administrativas confirman su propia operación. El método de
consumo por venta no confirma: lo usa la UoW de Pagos para que pago, pedido,
stock y movimientos se persistan juntos.
"""
from collections import defaultdict
import re
import unicodedata
from datetime import datetime, time
from decimal import Decimal
from typing import Any, Callable

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.models.incidente_inventario import IncidenteInventario
from app.models.categoria import Categoria
from app.models.insumo import Insumo
from app.models.movimiento_inventario import MovimientoInventario
from app.models.pedido import Pedido
from app.models.producto import Producto
from app.models.sede import Sede
from app.models.receta import Receta
from app.core.domain.tiempo import ahora_lima
from app.utils.decorators import verificar_sede

from app.modules.inventario.application.service import ErrorCasoUsoInventario
from app.modules.inventario.infrastructure.kardex_excel import construir_libro
from app.modules.inventario.domain import (
    CATEGORIA_BEBIDAS, calcular_consumo_por_insumo, consumo_diario, cobertura_visible, datos_suficientes, dias_con_historial, estado_stock, necesita_reposicion, reposicion_sugerida, saldo_inicial, totales_periodo, valorizar, cantidad_receta_sugerida, nombre_insumo, normalizar_nombre, productos_sin_stock, unidad_sugerida,
)


def _slug(texto: str) -> str:
    """«Sede Central» -> «sede-central» (ASCII, para nombres de archivo)."""
    ascii_ = unicodedata.normalize("NFD", texto).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", ascii_).strip("-") or "sede"


class SqlAlchemyOperacionesInventario:
    """Implementación SQLAlchemy del puerto administrativo y de venta."""

    def __init__(self, session: Any, menu: Any, registrar_auditoria: Callable[..., None]) -> None:
        self._session = session
        self._menu = menu
        self._registrar_auditoria = registrar_auditoria

    def listar_insumos(self, sede_id: int | None) -> list[dict]:
        consulta = self._session.query(Insumo).order_by(Insumo.nombre)
        if sede_id is not None:
            consulta = consulta.filter(Insumo.sede_id == sede_id)
        insumos = consulta.all()
        con_movimientos = self._ids_con_movimientos([i.id for i in insumos])
        return [{**insumo.to_dict(), "tiene_movimientos": insumo.id in con_movimientos} for insumo in insumos]

    def _ids_con_movimientos(self, insumo_ids: list[int]) -> set[int]:
        if not insumo_ids:
            return set()
        filas = self._session.query(MovimientoInventario.insumo_id).filter(MovimientoInventario.insumo_id.in_(insumo_ids)).distinct().all()
        return {insumo_id for (insumo_id,) in filas}

    def crear_insumo(self, datos: dict, sede_id: int, actor_id: int) -> dict:
        nombre = datos["nombre"].strip()
        if self._session.query(Insumo).filter_by(sede_id=sede_id, nombre=nombre).first():
            raise ErrorCasoUsoInventario("Ya existe un insumo con ese nombre en esta sede.", 409, "nombre")
        stock_inicial = self._decimal(datos.get("stock_actual", 0))
        if stock_inicial < 0:
            raise ErrorCasoUsoInventario("El stock inicial no puede ser negativo.", 400, "stock_actual")
        insumo = Insumo(
            sede_id=sede_id,
            nombre=nombre,
            unidad=datos["unidad"],
            stock_actual=stock_inicial,
            stock_minimo=self._decimal(datos.get("stock_minimo", 0)),
            activo=True,
            categoria=datos.get("categoria"),
        )
        self._session.add(insumo)
        self._session.flush()
        if stock_inicial:
            self._agregar_movimiento(
                insumo=insumo,
                tipo="ENTRADA",
                cantidad=stock_inicial,
                usuario_id=actor_id,
                motivo="Stock inicial",
                costo_unitario=datos.get("costo_unitario"),
            )
        self._session.commit()
        self._registrar_auditoria(actor_id, sede_id, "CREAR", "insumos", insumo.id, datos_despues=insumo.to_dict())
        return insumo.to_dict()

    def actualizar_insumo(self, insumo_id: int, datos: dict, sede_id: int | None, actor_id: int) -> dict:
        insumo = self._obtener_insumo_autorizado(insumo_id, sede_id)
        antes = insumo.to_dict()
        if "nombre" in datos:
            nombre = datos["nombre"].strip()
            repetido = self._session.query(Insumo).filter(
                Insumo.sede_id == insumo.sede_id, Insumo.nombre == nombre, Insumo.id != insumo.id
            ).first()
            if repetido:
                raise ErrorCasoUsoInventario("Ya existe un insumo con ese nombre en esta sede.", 409, "nombre")
            insumo.nombre = nombre
        if "unidad" in datos and datos["unidad"] != insumo.unidad and insumo.id in self._ids_con_movimientos([insumo.id]):
            raise ErrorCasoUsoInventario("No se puede cambiar la unidad porque ya tiene movimientos.", 409, "unidad")
        for campo in ("unidad", "stock_minimo", "activo", "categoria"):
            if campo in datos:
                setattr(insumo, campo, self._decimal(datos[campo]) if campo == "stock_minimo" else datos[campo])
        if insumo.activo != antes["activo"]:
            # Desactivar o reactivar cambia qué recetas cuentan para el agotado automático.
            self._session.flush()
            self._actualizar_agotamiento_para_insumos({insumo.id})
        self._session.commit()
        self._registrar_auditoria(actor_id, insumo.sede_id, "EDITAR", "insumos", insumo.id, antes, insumo.to_dict())
        return {**insumo.to_dict(), "tiene_movimientos": insumo.id in self._ids_con_movimientos([insumo.id])}

    def reactivar_insumo(self, insumo_id: int, sede_id: int | None, actor_id: int) -> dict:
        """Vuelve a activar un insumo desactivado de la sede del administrador y recalcula el agotado de sus productos."""
        insumo = self._session.get(Insumo, insumo_id)
        if not insumo:
            raise ErrorCasoUsoInventario("Insumo no encontrado.", 404)
        if sede_id is not None and insumo.sede_id != sede_id:
            # A diferencia del resto del módulo (404), reactivar responde 403 por pedido expreso.
            raise ErrorCasoUsoInventario("No tienes permiso para reactivar insumos de otra sede.", 403)
        if insumo.activo:
            return {**insumo.to_dict(), "tiene_movimientos": insumo.id in self._ids_con_movimientos([insumo.id])}
        antes = insumo.to_dict()
        insumo.activo = True
        self._session.flush()
        self._actualizar_agotamiento_para_insumos({insumo.id})
        self._session.commit()
        self._registrar_auditoria(actor_id, insumo.sede_id, "EDITAR", "insumos", insumo.id, antes, insumo.to_dict())
        return {**insumo.to_dict(), "tiene_movimientos": insumo.id in self._ids_con_movimientos([insumo.id])}

    def registrar_reposicion(self, insumo_id: int, cantidad: Any, motivo: str | None, sede_id: int | None, actor_id: int, costo_unitario: Any = None) -> dict:
        insumo = self._obtener_insumo_autorizado(insumo_id, sede_id)
        cantidad_decimal = self._decimal(cantidad)
        if cantidad_decimal <= 0:
            raise ErrorCasoUsoInventario("La reposición debe ser mayor que cero.", 400, "cantidad")
        antes = insumo.to_dict()
        insumo.stock_actual = self._decimal(insumo.stock_actual) + cantidad_decimal
        movimiento = self._agregar_movimiento(insumo, "ENTRADA", cantidad_decimal, actor_id, motivo or "Reposición manual", costo_unitario=costo_unitario)
        self._actualizar_agotamiento_para_insumos({insumo.id})
        self._session.commit()
        self._registrar_auditoria(actor_id, insumo.sede_id, "EDITAR", "insumos", insumo.id, antes, insumo.to_dict())
        return {"insumo": insumo.to_dict(), "movimiento": movimiento.to_dict()}

    def registrar_ajuste(self, insumo_id: int, stock_objetivo: Any, motivo: str, sede_id: int | None, actor_id: int) -> dict:
        insumo = self._obtener_insumo_autorizado(insumo_id, sede_id)
        objetivo = self._decimal(stock_objetivo)
        if objetivo < 0:
            raise ErrorCasoUsoInventario("El stock resultante no puede ser negativo.", 400, "stock_actual")
        antes = insumo.to_dict()
        diferencia = objetivo - self._decimal(insumo.stock_actual)
        insumo.stock_actual = objetivo
        movimiento = self._agregar_movimiento(insumo, "AJUSTE", diferencia, actor_id, motivo)
        self._actualizar_agotamiento_para_insumos({insumo.id})
        self._session.commit()
        self._registrar_auditoria(actor_id, insumo.sede_id, "EDITAR", "insumos", insumo.id, antes, insumo.to_dict())
        return {"insumo": insumo.to_dict(), "movimiento": movimiento.to_dict()}

    def _consulta_movimientos(self, filtros: dict, sede_id: int | None):
        consulta = self._session.query(MovimientoInventario).join(Insumo)
        if sede_id is not None:
            consulta = consulta.filter(Insumo.sede_id == sede_id)
        if filtros.get("insumo_id"):
            consulta = consulta.filter(MovimientoInventario.insumo_id == filtros["insumo_id"])
        if filtros.get("tipo"):
            consulta = consulta.filter(MovimientoInventario.tipo == filtros["tipo"])
        if filtros.get("fecha_desde"):
            consulta = consulta.filter(MovimientoInventario.created_at >= filtros["fecha_desde"])
        if filtros.get("fecha_hasta"):
            consulta = consulta.filter(MovimientoInventario.created_at <= filtros["fecha_hasta"])
        codigo = (filtros.get("codigo") or "").strip()
        if codigo:
            patron = "%" + codigo.upper().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            consulta = consulta.join(Pedido, MovimientoInventario.pedido_id == Pedido.id).filter(Pedido.codigo.like(patron, escape="\\"))
        return consulta

    def _valorizacion(self, insumo_ids: set[int], hasta: datetime | None = None) -> dict[int, dict]:
        """Valoriza por promedio ponderado todo el historial de cada insumo (hasta la fecha dada) y lo indexa por movimiento."""
        if not insumo_ids:
            return {}
        consulta = self._session.query(MovimientoInventario).filter(MovimientoInventario.insumo_id.in_(insumo_ids))
        if hasta is not None:
            consulta = consulta.filter(MovimientoInventario.created_at <= hasta)
        por_insumo: defaultdict[int, list] = defaultdict(list)
        for mov in consulta.order_by(MovimientoInventario.created_at, MovimientoInventario.id).all():
            por_insumo[mov.insumo_id].append(mov)
        resultado: dict[int, dict] = {}
        for movs in por_insumo.values():
            valores = valorizar([
                {"tipo": m.tipo, "cantidad": m.cantidad, "stock_resultante": m.stock_resultante, "costo_unitario": m.costo_unitario}
                for m in movs
            ])
            for mov, valor in zip(movs, valores):
                resultado[mov.id] = valor
        return resultado

    @staticmethod
    def _responsable(mov: MovimientoInventario) -> str:
        return mov.usuario.nombre if mov.usuario else "Sistema"

    def listar_movimientos(self, filtros: dict, sede_id: int | None) -> dict:
        consulta = self._consulta_movimientos(filtros, sede_id).order_by(
            MovimientoInventario.created_at.desc(), MovimientoInventario.id.desc()
        )
        pagina = max(int(filtros.get("pagina", 1)), 1)
        por_pagina = min(max(int(filtros.get("por_pagina", 20)), 1), 100)
        resultado = consulta.paginate(page=pagina, per_page=por_pagina, error_out=False)
        movimientos = resultado.items
        codigos = {pid: codigo for pid, codigo in self._session.query(Pedido.id, Pedido.codigo).filter(Pedido.id.in_([m.pedido_id for m in movimientos if m.pedido_id] or [0]))}
        valores = self._valorizacion({m.insumo_id for m in movimientos})
        items = []
        for mov in movimientos:
            valor = valores.get(mov.id, {})
            items.append({
                **mov.to_dict(),
                "unidad": mov.insumo.unidad if mov.insumo else None,
                "pedido_codigo": codigos.get(mov.pedido_id),
                "responsable": self._responsable(mov),
                "costo_unitario": float(valor["costo_unitario"]) if valor.get("costo_unitario") is not None else None,
                "costo_total": float(valor["costo_total"]) if valor.get("costo_total") is not None else None,
                "saldo_valorizado": float(valor["saldo_valorizado"]) if valor.get("saldo_valorizado") is not None else None,
            })
        return {"items": items, "total": resultado.total, "pagina": pagina, "por_pagina": por_pagina, "paginas": resultado.pages}

    def resumen_movimientos(self, filtros: dict, sede_id: int | None) -> dict:
        """Cantidad de movimientos por tipo en el periodo y, si hay costos, el valor consumido por ventas (neto de reversiones)."""
        movimientos = self._consulta_movimientos(filtros, sede_id).all()
        cuentas = {"ENTRADA": 0, "SALIDA_VENTA": 0, "AJUSTE": 0, "REVERSION": 0}
        for mov in movimientos:
            cuentas[mov.tipo] += 1
        valores = self._valorizacion({m.insumo_id for m in movimientos if m.tipo in ("SALIDA_VENTA", "REVERSION")}, filtros.get("fecha_hasta"))
        consumido = [valores[m.id]["costo_total"] for m in movimientos if m.tipo in ("SALIDA_VENTA", "REVERSION") and valores.get(m.id, {}).get("costo_total") is not None]
        return {
            "total": len(movimientos),
            "entradas": cuentas["ENTRADA"],
            "salidas_venta": cuentas["SALIDA_VENTA"],
            "ajustes": cuentas["AJUSTE"],
            "reversiones": cuentas["REVERSION"],
            "valor_consumido": float(-sum(consumido, Decimal("0"))) if consumido else None,
        }

    def exportar_kardex(self, filtros: dict, sede_id: int, actor_id: int) -> dict:
        """Arma el kardex del periodo [desde, hasta] de la sede y lo entrega como .xlsx; registra la exportación."""
        desde, hasta = filtros["desde"], filtros["hasta"]
        inicio, fin = datetime.combine(desde, time.min), datetime.combine(hasta, time.max)
        dias = (hasta - desde).days + 1
        sede = self._session.get(Sede, sede_id)
        consulta = self._session.query(Insumo).filter(Insumo.sede_id == sede_id)
        if filtros.get("insumo_id"):
            consulta = consulta.filter(Insumo.id == filtros["insumo_id"])
            if consulta.first() is None:
                raise ErrorCasoUsoInventario("Insumo no encontrado.", 404, "insumo_id")
        insumos = consulta.order_by(Insumo.categoria, Insumo.nombre).all()
        ids = {i.id for i in insumos}
        por_insumo: defaultdict[int, list] = defaultdict(list)
        if ids:
            for mov in (
                self._session.query(MovimientoInventario)
                .filter(MovimientoInventario.insumo_id.in_(ids), MovimientoInventario.created_at <= fin)
                .order_by(MovimientoInventario.created_at, MovimientoInventario.id)
                .all()
            ):
                por_insumo[mov.insumo_id].append(mov)
        codigos = {pid: codigo for pid, codigo in self._session.query(Pedido.id, Pedido.codigo).filter(Pedido.id.in_({m.pedido_id for ms in por_insumo.values() for m in ms if m.pedido_id} or {0}))}
        filas = []
        hay_costos = False
        for insumo in insumos:
            movs = por_insumo.get(insumo.id, [])
            valores = valorizar([{"tipo": m.tipo, "cantidad": m.cantidad, "stock_resultante": m.stock_resultante, "costo_unitario": m.costo_unitario} for m in movs])
            en_periodo = [(m, v) for m, v in zip(movs, valores) if m.created_at >= inicio]
            # Saldo inicial = stock actual menos todo lo movido desde el inicio del periodo hasta hoy (incluye lo posterior al periodo).
            posteriores = [m.cantidad for m in self._session.query(MovimientoInventario).filter(MovimientoInventario.insumo_id == insumo.id, MovimientoInventario.created_at >= inicio)]
            inicial = saldo_inicial(insumo.stock_actual, posteriores)
            totales = totales_periodo([{"tipo": m.tipo, "cantidad": m.cantidad} for m, _ in en_periodo])
            final = inicial + totales["entradas"] - totales["salidas"] + totales["ajustes"] + totales["reversiones"]
            # Consumo = salidas por venta netas de reversiones, repartidas desde el primer movimiento del insumo en el periodo
            # (un insumo nuevo no se divide entre todo el periodo).
            historial = dias_con_historial(en_periodo[0][0].created_at.date() if en_periodo else None, hasta)
            consumo = consumo_diario(max(totales["salidas"] - totales["reversiones"], Decimal("0")), historial)
            n_salidas = sum(1 for m, _ in en_periodo if m.tipo == "SALIDA_VENTA")
            suficientes = datos_suficientes(historial, n_salidas, consumo)
            cobertura, etiqueta_cobertura = cobertura_visible(final, consumo, suficientes)
            previos = [v for m, v in zip(movs, valores) if m.created_at < inicio]
            promedio_final = valores[-1]["costo_promedio"] if valores else None
            # El costo promedio y el valor del saldo final se toman al cierre del periodo (no de movimientos posteriores).
            if en_periodo:
                promedio_final = en_periodo[-1][1]["costo_promedio"]
            elif previos:
                promedio_final = previos[-1]["costo_promedio"]
            promedio_inicial = previos[-1]["costo_promedio"] if previos else None
            hay_costos = hay_costos or promedio_final is not None
            cobertura_actual, etiqueta_actual = cobertura_visible(insumo.stock_actual, consumo, suficientes)
            # Un insumo desactivado solo aparece cuando se pide incluirlos (aunque haya tenido movimientos en el periodo).
            if not insumo.activo and not filtros.get("incluir_desactivados"):
                continue
            filas.append({
                "nombre": insumo.nombre, "unidad": insumo.unidad, "categoria": insumo.categoria,
                "stock_minimo": insumo.stock_minimo, "stock_actual": insumo.stock_actual,
                "saldo_inicial": inicial, **totales, "stock_final": final,
                "activo": insumo.activo,
                "estado": estado_stock(final, insumo.stock_minimo) if insumo.activo else "Desactivado",
                "consumo_diario": consumo, "cobertura": cobertura, "cobertura_etiqueta": etiqueta_cobertura,
                "dias_historial": historial, "salidas_venta_n": n_salidas, "datos_suficientes": suficientes,
                "costo_promedio": promedio_final,
                "valor_stock": (final * promedio_final).quantize(Decimal("0.01")) if promedio_final is not None else None,
                "saldo_inicial_valorizado": (inicial * promedio_inicial).quantize(Decimal("0.01")) if promedio_inicial is not None else None,
                "reposicion": {
                    # Un insumo desactivado nunca se sugiere para reponer.
                    "necesita": insumo.activo and necesita_reposicion(insumo.stock_actual, insumo.stock_minimo, cobertura_actual, suficientes),
                    "cobertura": cobertura_actual,
                    "cobertura_etiqueta": etiqueta_actual,
                    "sugerida": reposicion_sugerida(consumo, insumo.stock_actual, insumo.stock_minimo, suficientes),
                },
                "movimientos": [
                    {
                        "id": m.id, "fecha": m.created_at, "tipo": m.tipo, "cantidad": m.cantidad, "stock_resultante": m.stock_resultante,
                        "pedido_codigo": codigos.get(m.pedido_id), "motivo": m.motivo, "responsable": self._responsable(m),
                        "documento": " · ".join(p for p in (codigos.get(m.pedido_id), m.motivo) if p) or "—",
                        "costo_unitario": v["costo_unitario"], "costo_total": v["costo_total"], "saldo_valorizado": v["saldo_valorizado"],
                    }
                    for m, v in en_periodo if not filtros.get("tipo") or m.tipo == filtros["tipo"]
                ],
            })
        contenido = construir_libro({
            "sede": sede.nombre if sede else str(sede_id), "desde": desde, "hasta": hasta, "dias": dias,
            "generado": ahora_lima(), "hay_costos": hay_costos, "insumos": filas,
        })
        self._registrar_auditoria(
            actor_id, sede_id, "EXPORTAR", "inventario", None,
            datos_despues={"sede_id": sede_id, "fecha_desde": desde.isoformat(), "fecha_hasta": hasta.isoformat(), "formato": "XLSX",
                           "insumo_id": filtros.get("insumo_id"), "tipo": filtros.get("tipo"),
                           "incluir_desactivados": bool(filtros.get("incluir_desactivados"))},
        )
        return {"nombre": f"kardex-{_slug(sede.nombre if sede else str(sede_id))}-{desde.isoformat()}-{hasta.isoformat()}.xlsx", "contenido": contenido}

    def obtener_receta(self, producto_id: int, sede_id: int | None) -> dict:
        producto = self._obtener_producto_autorizado(producto_id, sede_id)
        recetas = self._session.query(Receta).filter_by(producto_id=producto.id).all()
        return {
            "producto_id": producto.id,
            "ingredientes": [
                {"insumo_id": receta.insumo_id, "nombre": receta.insumo.nombre, "unidad": receta.insumo.unidad, "cantidad": float(receta.cantidad)}
                for receta in recetas
            ],
        }

    def reemplazar_receta(self, producto_id: int, ingredientes: list[dict], sede_id: int | None, actor_id: int) -> dict:
        producto = self._obtener_producto_autorizado(producto_id, sede_id)
        ids = [ingrediente["insumo_id"] for ingrediente in ingredientes]
        if len(ids) != len(set(ids)):
            raise ErrorCasoUsoInventario("Un insumo solo puede aparecer una vez en la receta.", 400, "ingredientes")
        insumos = {insumo.id: insumo for insumo in self._session.query(Insumo).filter(Insumo.id.in_(ids)).all()} if ids else {}
        if len(insumos) != len(ids) or any(insumo.sede_id != producto.sede_id or not insumo.activo for insumo in insumos.values()):
            raise ErrorCasoUsoInventario("Todos los insumos de la receta deben existir y pertenecer a la sede del producto.", 400, "ingredientes")
        self._session.query(Receta).filter_by(producto_id=producto.id).delete(synchronize_session=False)
        for ingrediente in ingredientes:
            cantidad = self._decimal(ingrediente["cantidad"])
            if cantidad <= 0:
                raise ErrorCasoUsoInventario("La cantidad de una receta debe ser mayor que cero.", 400, "ingredientes")
            self._session.add(Receta(producto_id=producto.id, insumo_id=ingrediente["insumo_id"], cantidad=cantidad))
        self._session.flush()
        self._actualizar_agotamiento_productos({producto.id})
        self._session.commit()
        self._registrar_auditoria(actor_id, producto.sede_id, "EDITAR", "recetas", producto.id, datos_despues={"ingredientes": [{"insumo_id": fila["insumo_id"], "cantidad": float(fila["cantidad"])} for fila in ingredientes]})
        return self.obtener_receta(producto.id, sede_id)

    def crear_insumos_lote(self, items: list[dict], sede_id: int, actor_id: int) -> dict:
        """Todo o nada: crea varios insumos; el nombre es único por sede comparando sin tildes ni mayúsculas."""
        existentes = {normalizar_nombre(i.nombre): i.nombre for i in self._session.query(Insumo).filter_by(sede_id=sede_id).all()}
        vistos: set[str] = set()
        preparados = []
        for indice, item in enumerate(items):
            nombre = " ".join(item["nombre"].split())
            clave = normalizar_nombre(nombre)
            if len(nombre) < 2:
                raise ErrorCasoUsoInventario("El nombre del insumo debe tener al menos 2 caracteres.", 400, f"items.{indice}.nombre")
            if clave in existentes:
                raise ErrorCasoUsoInventario(f"Ya existe un insumo llamado «{existentes[clave]}» en esta sede.", 409, f"items.{indice}.nombre")
            if clave in vistos:
                raise ErrorCasoUsoInventario(f"«{nombre}» está repetido en la lista.", 409, f"items.{indice}.nombre")
            vistos.add(clave)
            stock, minimo = self._decimal(item["stock_actual"]), self._decimal(item["stock_minimo"])
            if stock < 0 or minimo < 0:
                raise ErrorCasoUsoInventario("El stock y el mínimo no pueden ser negativos.", 400, f"items.{indice}.stock_actual")
            preparados.append((nombre, item["unidad"], item.get("categoria"), stock, minimo, item.get("costo_unitario")))
        creados = []
        try:
            for nombre, unidad, categoria, stock, minimo, costo in preparados:
                insumo = Insumo(sede_id=sede_id, nombre=nombre, unidad=unidad, categoria=categoria, stock_actual=stock, stock_minimo=minimo, activo=True)
                self._session.add(insumo)
                self._session.flush()
                if stock:
                    self._agregar_movimiento(insumo, "ENTRADA", stock, actor_id, "Stock inicial", costo_unitario=costo)
                creados.append(insumo)
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        for insumo in creados:
            self._registrar_auditoria(actor_id, sede_id, "CREAR", "insumos", insumo.id, datos_despues=insumo.to_dict())
        return {"insumos_creados": len(creados), "insumos": [i.to_dict() for i in creados]}

    def listar_productos_desde_carta(self, categoria_ids: list[int], sede_id: int) -> dict:
        """Estado de cada producto activo de las categorías: sin control, con receta o con insumo ya registrado.

        Cada producto trae sus opciones por unidad (UNIDAD o L) con el nombre de insumo, la cantidad de receta sugerida
        y el insumo existente de la sede, si lo hay; así el cliente no duplica las reglas de nombres ni de cantidades.
        """
        categorias = [self._categoria_de_sede(categoria_id, sede_id) for categoria_id in dict.fromkeys(categoria_ids)]
        productos = (
            self._session.query(Producto)
            .filter(Producto.categoria_id.in_([c.id for c in categorias]), Producto.sede_id == sede_id, Producto.activo.is_(True))
            .order_by(Producto.categoria_id, Producto.nombre)
            .all()
        )
        con_receta = {pid for (pid,) in self._session.query(Receta.producto_id).filter(Receta.producto_id.in_([p.id for p in productos] or [0])).distinct()}
        insumos = {normalizar_nombre(i.nombre): i for i in self._session.query(Insumo).filter_by(sede_id=sede_id).all()}
        items = []
        for producto in productos:
            sugerida = unidad_sugerida(producto.nombre)
            opciones = {}
            for unidad in ("UNIDAD", "L"):
                nombre = nombre_insumo(producto.nombre, unidad)
                existente = insumos.get(normalizar_nombre(nombre))
                opciones[unidad] = {
                    "nombre_insumo": nombre,
                    "cantidad_receta": float(cantidad_receta_sugerida(producto.nombre, unidad)),
                    "insumo": existente.to_dict() if existente else None,
                }
            insumo = opciones[sugerida]["insumo"]
            if producto.id in con_receta:
                estado = "CON_RECETA"
            elif insumo:
                estado = "INSUMO_EXISTENTE"
            else:
                estado = "SIN_CONTROL"
            items.append({
                "id": producto.id, "nombre": producto.nombre, "categoria_id": producto.categoria_id, "estado": estado,
                "unidad_sugerida": sugerida, "opciones": opciones, "insumo": insumo,
            })
        respuesta = {"categorias": [{"id": c.id, "nombre": c.nombre} for c in categorias], "productos": items}
        if len(categorias) == 1:
            respuesta["categoria"] = respuesta["categorias"][0]
        return respuesta

    def crear_desde_carta(self, categoria_id: int | None, items: list[dict], sede_id: int, actor_id: int) -> dict:
        """Todo o nada: una sola transacción crea/reutiliza insumos y arma una receta por producto.

        UNIDAD usa el nombre exacto del producto; L usa el nombre sin tamaño, de modo que «Chicha morada (vaso)» y
        «Chicha morada (jarra)» comparten un único insumo. Todo insumo creado queda en la categoría «Bebidas».
        """
        categoria = self._categoria_de_sede(categoria_id, sede_id) if categoria_id is not None else None
        ids = [item["producto_id"] for item in items]
        if len(ids) != len(set(ids)):
            raise ErrorCasoUsoInventario("Un producto no puede repetirse en la selección.", 400, "items")
        productos = {p.id: p for p in self._session.query(Producto).filter(Producto.id.in_(ids)).all()}
        for producto_id in ids:
            producto = productos.get(producto_id)
            if not producto or producto.sede_id != sede_id or (categoria is not None and producto.categoria_id != categoria.id):
                raise ErrorCasoUsoInventario("Hay productos que no pertenecen a la sede o a la categoría indicadas.", 400, "items")
        con_receta = {pid for (pid,) in self._session.query(Receta.producto_id).filter(Receta.producto_id.in_(ids)).distinct()}
        existentes = {normalizar_nombre(i.nombre): i for i in self._session.query(Insumo).filter_by(sede_id=sede_id).all()}
        tratados: dict[str, Insumo] = {}
        creados, reutilizados, omitidos, auditorias, recetas = [], [], [], [], 0
        try:
            for item in items:
                producto = productos[item["producto_id"]]
                if producto.id in con_receta:
                    omitidos.append({"producto_id": producto.id, "nombre": producto.nombre})
                    continue
                unidad = item.get("unidad") or "UNIDAD"
                stock, minimo = self._decimal(item["stock_actual"]), self._decimal(item["stock_minimo"])
                if stock < 0 or minimo < 0:
                    raise ErrorCasoUsoInventario("El stock y el mínimo no pueden ser negativos.", 400, "items")
                cantidad = self._decimal(item["cantidad_receta"]) if item.get("cantidad_receta") is not None else cantidad_receta_sugerida(producto.nombre, unidad)
                if cantidad <= 0:
                    raise ErrorCasoUsoInventario(f"La cantidad de receta de «{producto.nombre}» debe ser mayor que cero.", 400, "items")
                nombre = nombre_insumo(producto.nombre, unidad)
                if len(nombre) > 80:
                    raise ErrorCasoUsoInventario(f"El nombre «{nombre}» supera los 80 caracteres de un insumo.", 400, "items")
                clave = normalizar_nombre(nombre)
                insumo = tratados.get(clave)
                if insumo is not None:
                    if insumo.unidad != unidad:
                        raise ErrorCasoUsoInventario(f"«{insumo.nombre}» no puede medirse en unidades distintas en la misma operación.", 400, "items")
                    # Varios productos del mismo insumo (vaso y jarra): el stock inicial se registra una sola vez.
                elif clave in existentes:
                    insumo = existentes[clave]
                    if not insumo.activo or insumo.unidad != unidad:
                        raise ErrorCasoUsoInventario(
                            f"Ya existe el insumo «{insumo.nombre}» pero está desactivado o no se mide en esa unidad; resuélvelo antes.", 409, "items")
                    if stock > 0:
                        antes = insumo.to_dict()
                        insumo.stock_actual = self._decimal(insumo.stock_actual) + stock
                        self._agregar_movimiento(insumo, "ENTRADA", stock, actor_id, "Stock inicial al vincular desde la carta", costo_unitario=item.get("costo_unitario"))
                        auditorias.append(("EDITAR", "insumos", insumo, antes))
                    reutilizados.append(insumo)
                    tratados[clave] = insumo
                else:
                    insumo = Insumo(sede_id=sede_id, nombre=nombre, unidad=unidad, categoria=CATEGORIA_BEBIDAS, stock_actual=stock, stock_minimo=minimo, activo=True)
                    self._session.add(insumo)
                    self._session.flush()
                    if stock:
                        self._agregar_movimiento(insumo, "ENTRADA", stock, actor_id, "Stock inicial", costo_unitario=item.get("costo_unitario"))
                    creados.append(insumo)
                    auditorias.append(("CREAR", "insumos", insumo, None))
                    tratados[clave] = insumo
                self._session.add(Receta(producto_id=producto.id, insumo_id=insumo.id, cantidad=cantidad))
                recetas += 1
                auditorias.append(("EDITAR", "recetas", producto, {"ingredientes": [{"insumo_id": insumo.id, "cantidad": float(cantidad)}]}))
            self._session.flush()
            self._actualizar_agotamiento_productos({p.id for p in productos.values() if p.id not in con_receta})
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        for accion, entidad, objeto, extra in auditorias:
            if entidad == "insumos":
                self._registrar_auditoria(actor_id, sede_id, accion, entidad, objeto.id, extra, objeto.to_dict())
            else:
                self._registrar_auditoria(actor_id, sede_id, accion, entidad, objeto.id, datos_despues=extra)
        return {
            "insumos_creados": len(creados),
            "insumos_reutilizados": len(reutilizados),
            "recetas_creadas": recetas,
            "omitidos": omitidos,
        }

    def _categoria_de_sede(self, categoria_id: int, sede_id: int) -> Categoria:
        categoria = self._session.get(Categoria, categoria_id)
        if not categoria or categoria.sede_id != sede_id:
            raise ErrorCasoUsoInventario("Categoría no encontrada.", 404, "categoria_id")
        return categoria

    def verificar_disponibilidad_pedido(self, pedido: Any) -> dict:
        """Consulta antes de iniciar el cobro, sin reservar stock todavía."""
        requerimientos = self._requerimientos_pedido(pedido)
        faltantes = self._faltantes(requerimientos)
        return {"disponible": not faltantes, "faltantes": faltantes}

    def descontar_por_venta(self, pedido: Any) -> dict:
        """Descuenta una venta en la UoW externa, de forma atómica e idempotente."""
        requerimientos = self._requerimientos_pedido(pedido)
        if not requerimientos:
            return {"aplicado": False, "idempotente": False, "productos": set(), "stock_bajo": []}
        try:
            with self._session.begin_nested():
                existentes = self._session.query(MovimientoInventario.insumo_id).filter(
                    MovimientoInventario.pedido_id == pedido.id,
                    MovimientoInventario.tipo == "SALIDA_VENTA",
                    MovimientoInventario.insumo_id.in_(requerimientos),
                ).all()
                if existentes:
                    if len(existentes) == len(requerimientos):
                        return {"aplicado": False, "idempotente": True, "productos": set(), "stock_bajo": []}
                    raise RuntimeError("Movimientos de venta parciales para el pedido.")

                insumos = {
                    insumo.id: insumo
                    for insumo in self._session.query(Insumo)
                    .filter(Insumo.id.in_(requerimientos), Insumo.activo.is_(True))
                    .order_by(Insumo.id)
                    .with_for_update()
                    .all()
                }
                faltantes = self._faltantes(requerimientos, insumos)
                if faltantes:
                    return {"aplicado": False, "idempotente": False, "sin_stock": True, "faltantes": faltantes}

                for insumo_id, requerido in requerimientos.items():
                    actualizado = self._session.execute(
                        update(Insumo)
                        .where(Insumo.id == insumo_id, Insumo.stock_actual >= requerido)
                        .values(stock_actual=Insumo.stock_actual - requerido)
                    ).rowcount
                    if actualizado != 1:
                        raise RuntimeError("El stock cambió durante el descuento.")
                self._session.flush()
                actualizados = {insumo.id: insumo for insumo in self._session.query(Insumo).filter(Insumo.id.in_(requerimientos)).all()}
                for insumo_id, requerido in requerimientos.items():
                    self._agregar_movimiento(
                        actualizados[insumo_id], "SALIDA_VENTA", -requerido, None,
                        f"Venta del pedido {pedido.codigo}", pedido.id,
                    )
                self._session.flush()
                productos = self._productos_afectados_por_insumos(set(requerimientos))
                self._actualizar_agotamiento_productos(productos)
                stock_bajo = [insumo.to_dict() for insumo in actualizados.values() if insumo.stock_actual <= insumo.stock_minimo]
                return {"aplicado": True, "idempotente": False, "productos": productos, "stock_bajo": stock_bajo}
        except IntegrityError:
            return {"aplicado": False, "idempotente": True, "productos": set(), "stock_bajo": []}
        except RuntimeError as error:
            return {"aplicado": False, "idempotente": False, "sin_stock": True, "faltantes": [{"mensaje": str(error)}]}

    def revertir_venta(self, pedido: Any, actor_id: int | None) -> dict:
        """Devuelve al stock lo descontado por un pedido cancelado (idempotente)."""
        salidas = self._session.query(MovimientoInventario).filter_by(
            pedido_id=pedido.id, tipo="SALIDA_VENTA"
        ).all()
        if not salidas:
            return {"revertido": False}
        insumo_ids = [movimiento.insumo_id for movimiento in salidas]
        ya_revertidos = {
            insumo_id
            for (insumo_id,) in self._session.query(MovimientoInventario.insumo_id).filter(
                MovimientoInventario.pedido_id == pedido.id,
                MovimientoInventario.tipo == "REVERSION",
                MovimientoInventario.insumo_id.in_(insumo_ids),
            )
        }
        insumos = {
            insumo.id: insumo
            for insumo in self._session.query(Insumo)
            .filter(Insumo.id.in_(insumo_ids))
            .order_by(Insumo.id)
            .with_for_update()
            .all()
        }
        for movimiento in salidas:
            if movimiento.insumo_id in ya_revertidos:
                continue
            devuelto = -self._decimal(movimiento.cantidad)
            insumo = insumos[movimiento.insumo_id]
            insumo.stock_actual = self._decimal(insumo.stock_actual) + devuelto
            self._session.flush()
            self._agregar_movimiento(
                insumo, "REVERSION", devuelto, actor_id,
                f"Cancelación del pedido {pedido.codigo}", pedido.id,
            )
        self._session.flush()
        self._actualizar_agotamiento_productos(self._productos_afectados_por_insumos(set(insumo_ids)))
        return {"revertido": True}

    def registrar_incidente_post_pago(self, pago: Any, faltantes: list[dict]) -> None:
        """Deja la evidencia del faltante dentro de la misma UoW del pago."""
        if self._session.query(IncidenteInventario).filter_by(pago_id=pago.id).first():
            return
        self._session.add(IncidenteInventario(
            sede_id=pago.pedido.sede_id,
            pedido_id=pago.pedido.id,
            pago_id=pago.id,
            motivo="Stock insuficiente al confirmar un pago aprobado.",
            detalles={"faltantes": faltantes},
        ))

    def _requerimientos_pedido(self, pedido: Any) -> dict[int, Decimal]:
        detalles = [(detalle.producto_id, detalle.cantidad) for detalle in pedido.detalles]
        producto_ids = [producto_id for producto_id, _ in detalles]
        recetas_por_producto: defaultdict[int, list[tuple[int, Decimal]]] = defaultdict(list)
        if producto_ids:
            for receta in self._session.query(Receta).filter(Receta.producto_id.in_(producto_ids)).all():
                recetas_por_producto[receta.producto_id].append((receta.insumo_id, receta.cantidad))
        consumo = calcular_consumo_por_insumo(detalles, recetas_por_producto)
        if not consumo:
            return consumo
        # Un insumo desactivado ya no participa: ni se descuenta, ni bloquea la venta, ni genera alertas.
        activos = {i for (i,) in self._session.query(Insumo.id).filter(Insumo.id.in_(consumo), Insumo.activo.is_(True)).all()}
        return {insumo_id: cantidad for insumo_id, cantidad in consumo.items() if insumo_id in activos}

    def _faltantes(self, requerimientos: dict[int, Decimal], insumos: dict[int, Insumo] | None = None) -> list[dict]:
        if insumos is None:
            insumos = {insumo.id: insumo for insumo in self._session.query(Insumo).filter(Insumo.id.in_(requerimientos), Insumo.activo.is_(True)).all()}
        faltantes = []
        for insumo_id, requerido in requerimientos.items():
            insumo = insumos.get(insumo_id)
            if not insumo or self._decimal(insumo.stock_actual) < requerido:
                faltantes.append({
                    "insumo_id": insumo_id,
                    "nombre": insumo.nombre if insumo else "Insumo no disponible",
                    "requerido": float(requerido),
                    "disponible": float(insumo.stock_actual) if insumo else 0,
                })
        return faltantes

    def _actualizar_agotamiento_para_insumos(self, insumo_ids: set[int]) -> None:
        self._actualizar_agotamiento_productos(self._productos_afectados_por_insumos(insumo_ids))

    def _productos_afectados_por_insumos(self, insumo_ids: set[int]) -> set[int]:
        if not insumo_ids:
            return set()
        return {producto_id for (producto_id,) in self._session.query(Receta.producto_id).filter(Receta.insumo_id.in_(insumo_ids)).distinct().all()}

    def _actualizar_agotamiento_productos(self, producto_ids: set[int]) -> None:
        if not producto_ids:
            return
        recetas_por_producto: defaultdict[int, list[tuple[int, Decimal]]] = defaultdict(list)
        insumo_ids: set[int] = set()
        for receta in self._session.query(Receta).filter(Receta.producto_id.in_(producto_ids)).all():
            recetas_por_producto[receta.producto_id].append((receta.insumo_id, receta.cantidad))
            insumo_ids.add(receta.insumo_id)
        # Solo cuentan los insumos activos: uno desactivado no deja agotado el producto.
        stocks = {insumo.id: insumo.stock_actual for insumo in self._session.query(Insumo).filter(Insumo.id.in_(insumo_ids), Insumo.activo.is_(True)).all()}
        for producto_id, lineas in list(recetas_por_producto.items()):
            recetas_por_producto[producto_id] = [(i, c) for i, c in lineas if i in stocks]
        agotados = productos_sin_stock(recetas_por_producto, stocks)
        for producto_id in producto_ids:
            self._menu.marcar_agotado_automatico(producto_id, producto_id in agotados, confirmar=False)

    def _agregar_movimiento(self, insumo: Insumo, tipo: str, cantidad: Decimal, usuario_id: int | None, motivo: str | None, pedido_id: int | None = None, costo_unitario: Any = None) -> MovimientoInventario:
        movimiento = MovimientoInventario(
            insumo_id=insumo.id,
            tipo=tipo,
            cantidad=cantidad,
            stock_resultante=insumo.stock_actual,
            pedido_id=pedido_id,
            usuario_id=usuario_id,
            motivo=motivo,
            costo_unitario=self._costo(costo_unitario) if tipo == "ENTRADA" else None,
        )
        self._session.add(movimiento)
        return movimiento

    def _obtener_insumo_autorizado(self, insumo_id: int, sede_id: int | None) -> Insumo:
        insumo = self._session.get(Insumo, insumo_id)
        if not insumo:
            raise ErrorCasoUsoInventario("Insumo no encontrado.", 404)
        verificar_sede(sede_id, insumo.sede_id)
        return insumo

    def _obtener_producto_autorizado(self, producto_id: int, sede_id: int | None) -> Producto:
        producto = self._session.get(Producto, producto_id)
        if not producto:
            raise ErrorCasoUsoInventario("Producto no encontrado.", 404)
        verificar_sede(sede_id, producto.sede_id)
        return producto

    @staticmethod
    def _costo(valor: Any) -> Decimal | None:
        """Costo unitario opcional en soles con 4 decimales; vacío significa «sin costo»."""
        if valor is None or str(valor).strip() == "":
            return None
        costo = Decimal(str(valor)).quantize(Decimal("0.0001"))
        if costo < 0:
            raise ErrorCasoUsoInventario("El costo unitario no puede ser negativo.", 400, "costo_unitario")
        return costo

    @staticmethod
    def _decimal(valor: Any) -> Decimal:
        return Decimal(str(valor)).quantize(Decimal("0.001"))
