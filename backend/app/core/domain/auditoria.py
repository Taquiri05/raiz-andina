"""Políticas puras de auditoría transversal."""

ACCIONES = frozenset(("CREAR", "EDITAR", "ELIMINAR", "REEMBOLSAR", "CAMBIAR_ESTADO", "LOGIN", "EXPORTAR"))
# RN-16: también las acciones del Mozo (cierre de cuenta, liberación de mesa, aviso de reserva).
ROLES_AUDITABLES = frozenset(("ADMIN_SEDE", "SUPER_ADMIN", "MOZO"))
CAMPOS = {
    "usuarios": {"id", "nombre", "email", "telefono", "rol", "sede_id", "activo", "sesiones_cerradas", "restablecimiento"},
    "productos": {"id", "nombre", "descripcion", "precio", "imagen_url", "categoria_id", "sede_id", "activo", "agotado_manual", "agotado_auto", "etiquetas"},
    "recomendaciones_dia": {"id", "sede_id", "producto_id", "fecha"},
    "categorias": {"id", "sede_id", "nombre", "descripcion", "orden", "activo", "productos_movidos", "movidos_a"},
    "sedes": {"id", "nombre", "direccion", "telefono", "hora_apertura", "hora_cierre", "activa", "portada_url", "portadas"},
    "parametros": {"id", "clave", "valor", "sede_id"},
    "pedidos": {"id", "estado", "entregado_at"},
    "pagos": {"id", "estado", "monto", "pedido_id", "motivo", "estado_pedido_previo", "reembolso_id", "manual", "pedido_cancelado"},
    "insumos": {"id", "nombre", "unidad", "stock_actual", "stock_minimo", "activo", "categoria", "sede_id"},
    "recetas": {"ingredientes"},
    # Exportación del kardex de inventario: solo metadatos de la consulta, nunca filas.
    "inventario": {"sede_id", "fecha_desde", "fecha_hasta", "formato", "insumo_id", "tipo", "incluir_desactivados"},
    "cuentas": {"id", "estado", "metodo", "total", "mesa_id", "reserva_id", "aviso_reserva_confirmado"},
    "mesa": {"id", "estado", "sede_id", "numero", "capacidad", "tipo_ocasion", "activo"},
    "catalogo_cupones": {"id", "nombre", "puntos_requeridos", "tipo_descuento", "valor", "monto_minimo_pedido", "vigencia_dias", "nivel_minimo", "activo"},
    "fidelizacion_niveles": {"puntos_por_sol", "nivel_plata_min", "nivel_oro_min", "multiplicador_plata", "multiplicador_oro"},
    # D10: metadatos operativos de una exportación, nunca filas ni montos de ventas.
    "reportes": {"sede_id", "fecha_desde", "fecha_hasta", "formato", "modo"},
}


class ErrorConsultaAuditoria(Exception):
    """Error puro de validación de la consulta administrativa."""

    def __init__(self, mensaje: str, status_code: int = 400) -> None:
        self.mensaje = mensaje
        self.status_code = status_code
        super().__init__(mensaje)


def filtrar_datos(entidad: str, datos: dict | None) -> dict | None:
    """Retiene únicamente campos permitidos; nunca secretos de credenciales."""
    if datos is None:
        return None
    permitidos = CAMPOS[entidad]
    return {clave: valor for clave, valor in datos.items() if clave in permitidos}
