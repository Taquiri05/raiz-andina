"""Casos de uso de Reportes (HU-49): rango y dashboard histórico."""
from datetime import date, timedelta
from typing import Any

from app.core.application import Clock
from app.core.domain.tiempo import a_columna
from app.modules.reportes.domain.dashboard import (
    LIMITE_PLATILLOS_TOP,
    PlatilloTop,
    ResumenDelDia,
)
from app.modules.reportes.domain.ventas import (
    ErrorRangoVentas,
    ORDENES_PRODUCTOS,
    RangoVentas,
    comparar_periodos,
    periodo_anterior,
    productos_mas_vendidos_por_unidades,
    rango_ventas,
    resumir_ventas,
)

from .ports import ExportadorReportes, RepositorioReportes


class ErrorFormatoExportacion(ValueError):
    """Formato de descarga ajeno al contrato HU-50."""

    def __init__(self) -> None:
        self.mensaje = "El formato de exportación debe ser xlsx o pdf."
        self.codigo = "FORMATO_EXPORTACION_INVALIDO"
        super().__init__(self.mensaje)


class ServicioReportes:
    """Fachada compatible de los casos de uso de lectura de Reportes."""

    def __init__(
        self,
        repositorio: RepositorioReportes,
        clock: Clock,
        exportador: ExportadorReportes | None = None,
    ) -> None:
        self._repositorio = repositorio
        self._clock = clock
        self._exportador = exportador

    def dashboard_del_dia(self, sede_id: int | None = None) -> dict[str, Any]:
        """Contrato histórico, ahora calculado desde la consulta fuente D1."""
        hoy = a_columna(self._clock.now()).date()
        rango = RangoVentas(hoy, hoy)
        ventas = resumir_ventas(self._repositorio.filas_ventas(rango, sede_id), rango, None)
        platillos = sorted(
            ventas["por_producto"],
            key=lambda fila: (-fila["unidades"], fila["nombre"], fila["producto_id"] or 0),
        )[:LIMITE_PLATILLOS_TOP]
        resumen = ResumenDelDia(
            reservas_hoy=self._repositorio.contar_reservas_del_dia(hoy, sede_id),
            pedidos_hoy=ventas["resumen"]["cantidad_ventas"],
            ingresos_estimados=ventas["resumen"]["ventas_netas"],
            platillos_top=tuple(
                PlatilloTop(fila["nombre"], fila["unidades"]) for fila in platillos
            ),
        )
        return resumen.a_dict()

    def obtener_dashboard_ventas(
        self,
        desde: str | None,
        hasta: str | None,
        sede_id: int | None,
        incluir_sedes: bool,
        limite_productos: int | None = 10,
        orden_productos: str = "monto",
    ) -> dict[str, Any]:
        hoy = a_columna(self._clock.now()).date()
        rango = rango_ventas(desde, hasta, hoy)
        if orden_productos not in ORDENES_PRODUCTOS:
            raise ErrorRangoVentas("El orden de productos debe ser monto o unidades.", "ORDEN_INVALIDO")
        # Una sola consulta cubre el periodo y el anterior de igual duración; cada uno se resume por separado.
        anterior = periodo_anterior(rango)
        filas = self._repositorio.filas_ventas(RangoVentas(anterior.desde, rango.hasta), sede_id)
        respuesta = resumir_ventas(
            filas,
            rango,
            limite_productos,
            agrupar_productos_por_nombre=sede_id is None,
            orden_productos=orden_productos,
        )
        previo = resumir_ventas(filas, anterior, 0, incluir_productos=False)
        respuesta["comparacion"] = comparar_periodos(respuesta, previo, anterior)
        respuesta["rango"] = {"desde": rango.desde.isoformat(), "hasta": rango.hasta.isoformat()}
        respuesta["generado_en"] = a_columna(self._clock.now()).isoformat()
        if not incluir_sedes:
            respuesta.pop("por_sede", None)
        return respuesta

    def exportar_ventas(
        self,
        desde: str | None,
        hasta: str | None,
        sede_id: int | None,
        incluir_sedes: bool,
        formato: str,
    ) -> bytes:
        """HU-50: reutiliza D1 y solo cambia la representación descargable."""
        formato_normalizado = (formato or "").lower()
        if formato_normalizado not in {"xlsx", "pdf"}:
            raise ErrorFormatoExportacion()
        if self._exportador is None:
            raise RuntimeError("No se configuró el exportador de reportes.")
        datos = self.obtener_dashboard_ventas(
            desde=desde,
            hasta=hasta,
            sede_id=sede_id,
            # El comparativo por sede solo tiene sentido en el alcance global, no con una sede elegida.
            incluir_sedes=incluir_sedes and sede_id is None,
            limite_productos=None,
        )
        return self._exportador.exportar(datos, formato_normalizado)

    def productos_mas_vendidos(self, sede_id: int, hasta: date) -> tuple[int, ...]:
        """Puerto de lectura para Menú: top histórico D1 de una sede."""
        rango = RangoVentas(hasta - timedelta(days=29), hasta)
        filas = self._repositorio.filas_ventas(rango, sede_id)
        return tuple(
            fila["producto_id"]
            for fila in productos_mas_vendidos_por_unidades(filas, rango)
        )


class ObtenerDashboardVentas:
    """Nombre explícito del caso de uso HU-49 para consumidores nuevos."""

    def __init__(self, servicio: ServicioReportes) -> None:
        self._servicio = servicio

    def ejecutar(self, **kwargs) -> dict[str, Any]:
        return self._servicio.obtener_dashboard_ventas(**kwargs)


class ObtenerResumenDelDia:
    """Nombre explícito del caso de uso del contrato histórico RF-21."""

    def __init__(self, servicio: ServicioReportes) -> None:
        self._servicio = servicio

    def ejecutar(self, sede_id: int | None = None) -> dict[str, Any]:
        return self._servicio.dashboard_del_dia(sede_id)
