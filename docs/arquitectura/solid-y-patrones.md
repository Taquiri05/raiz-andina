# Principios SOLID y patrones de diseño

## 1. Introducción

Este documento describe los patrones de diseño y los principios SOLID aplicados en el backend de Raíz Andina (Sprint 2, IS-488).
El sistema sigue Clean Architecture como monolito modular: cada módulo se divide en `domain`, `application`, `infrastructure` y `presentation`.
Las referencias `archivo:línea` y los fragmentos corresponden al código del repositorio en la fecha de redacción.

## 2. Patrones de diseño aplicados

### 2.1 Puerto y adaptador: pasarela de pago

- **Uso:** los casos de uso de Pagos cobran, consultan y verifican webhooks sin depender del proveedor.
- **Puerto:** `PagoGateway`, en `backend/app/modules/pagos/application/ports.py:18`. El nombre `PasarelaPago` es un alias: `backend/app/integrations/pasarela_pago.py:8` es una fachada temporal que reexporta el contrato.
- **Adaptador:** `MercadoPagoPasarela`, en `backend/app/modules/pagos/infrastructure/mercadopago_gateway.py:256`.

`backend/app/modules/pagos/application/ports.py`, líneas 17-19:

```python
@runtime_checkable
class PagoGateway(Protocol):
    """Contrato independiente del proveedor de pago seleccionado."""
```

`backend/app/modules/pagos/infrastructure/mercadopago_gateway.py`, líneas 278-279:

```python
    def consultar_pago(self, payment_id: str) -> dict:
        return consultar_pago(payment_id)
```

- **Beneficio:** la forma de llamar a Mercado Pago queda en infraestructura y las pruebas pueden sustituir la pasarela.

### 2.2 Fábrica por configuración

- **Uso:** crear la pasarela activa a partir de la variable `PAGO_GATEWAY_CLASS` (`backend/config.py:87`).
- **Función:** `crear_pasarela_configurada`, en `backend/app/modules/pagos/infrastructure/gateway.py:18`. Es una función fábrica, no una clase. La aplicación la invoca en `backend/app/__init__.py:50`.

`backend/app/modules/pagos/infrastructure/gateway.py`, líneas 25-36:

```python
        clase_pasarela = getattr(import_module(modulo), nombre_clase)
        pasarela = clase_pasarela()
    except (ImportError, AttributeError, TypeError) as error:
        raise RuntimeError(
            f"No se pudo cargar la pasarela de pago configurada: {ruta_clase}."
        ) from error

    if not isinstance(pasarela, PagoGateway):
        raise RuntimeError(
            f"La clase configurada no implementa PasarelaPago: {ruta_clase}."
        )
    return pasarela
```

- **Beneficio:** se cambia el adaptador de cobro por configuración y un valor inválido detiene el arranque con un mensaje claro. La clase configurada debe poder construirse sin argumentos.

### 2.3 Repositorio con inversión de dependencias

- **Uso:** Menú declara en la capa de aplicación las operaciones de datos que necesita; infraestructura las implementa.
- **Puerto:** `OperacionesMenu`, en `backend/app/modules/menu/application/ports.py:10`.
- **Implementación:** `SqlAlchemyOperacionesMenu`, en `backend/app/modules/menu/infrastructure/repositories.py:20`. Cumple el `Protocol` por su estructura, sin heredar de él, y se conecta en `backend/app/modules/menu/bootstrap.py:31`.

`backend/app/modules/menu/application/ports.py`, líneas 10-15:

```python
class OperacionesMenu(Protocol):
    """Persistencia y consultas requeridas por los casos de uso de Menú."""

    def listar_categorias_publicas(self, sede_id: int | None, consulta_publica=None) -> list[dict]: ...
    def listar_categorias_admin(self, sede_id: int | None = None) -> list[dict]: ...
    def crear_categoria(self, datos: dict, actor_id: int | None = None) -> dict: ...
```

`backend/app/modules/menu/infrastructure/repositories.py`, líneas 27-34:

```python
    def __init__(
        self,
        session: Any,
        cache: RedisCartaCache,
        almacenamiento_imagenes: Any,
        registrar_auditoria: Callable[..., None],
        mas_vendidos: DestacadosMasVendidos | None = None,
    ) -> None:
```

- **Beneficio:** `MenuApplicationService` no importa SQLAlchemy y se prueba con un doble del puerto.

### 2.4 Unidad de trabajo

- **Uso:** agrupar las escrituras de un caso de uso en una transacción y publicar eventos solo después del commit.
- **Contrato:** `UnitOfWork`, en `backend/app/core/application/uow.py:7`.
- **Implementación:** `SqlAlchemyUnitOfWork`, en `backend/app/core/infrastructure/sqlalchemy/uow.py:11`.

`backend/app/core/infrastructure/sqlalchemy/uow.py`, líneas 34-43:

```python
    def commit(self) -> None:
        """Confirma la sesión y después despacha los eventos acumulados."""
        self._session.commit()
        self._committed = True
        for event in self.events.drain():
            self._publicar_sin_revertir(event)

    def rollback(self) -> None:
        self._session.rollback()
        self.events.discard()
```

- **Beneficio:** salir del contexto sin commit revierte los cambios y descarta los eventos pendientes.

### 2.5 Observador: bus de eventos

- **Uso:** otros módulos reaccionan a hechos como un pago confirmado sin que quien publica los conozca.
- **Buffer:** `AfterCommitEvents`, en `backend/app/core/application/events.py:7`.
- **Publicador:** `InProcessEventPublisher`, en `backend/app/core/infrastructure/events.py:11`, que adapta el bus de `backend/app/core/events.py:36`.
- **Suscripción de ejemplo:** `backend/app/modules/pagos/comprobante_bootstrap.py:126`.

`backend/app/core/application/events.py`, líneas 24-27:

```python
    def drain(self) -> tuple[DomainEvent, ...]:
        events = tuple(self._events)
        self._events.clear()
        return events
```

`backend/app/core/events.py`, líneas 38-41:

```python
    for handler in tuple(_suscriptores.get(evento, ())):
        try:
            handler(dict(datos))
        except Exception:
```

- **Beneficio:** el fallo de un suscriptor se registra y no afecta a la operación ya confirmada. El bus es síncrono y vive dentro del proceso. Algunos casos de uso publican directamente en él, sin pasar por la unidad de trabajo (por ejemplo, `backend/app/modules/pagos/reembolso_bootstrap.py:45`).

### 2.6 Caso de uso

- **Uso:** cada operación de aplicación tiene un punto de entrada independiente de HTTP y de la base de datos.
- **`RepetirPedido`:** `backend/app/modules/pedidos/application/repetir.py:12`; recibe sus puertos y ofrece `ejecutar`.
- **`MenuApplicationService`:** `backend/app/modules/menu/application/service.py:9`; es una fachada de varios casos de uso de Menú que en su mayoría delega en el puerto.

`backend/app/modules/pedidos/application/repetir.py`, líneas 22-27:

```python
    def ejecutar(self, pedido_id: int, usuario_id: int) -> dict[str, Any]:
        pedido = self.pedidos.obtener_para_repetir(pedido_id, usuario_id)
        if pedido is None:
            raise pedido_no_encontrado()
        sede = pedido["sede"]
        exigir_sede_activa(sede["activa"])
```

`backend/app/modules/menu/application/service.py`, líneas 16-19:

```python
    operaciones: OperacionesMenu

    def listar_categorias_publicas(self, sede_id: int | None = None, consulta_publica=None) -> list[dict]:
        return self.operaciones.listar_categorias_publicas(sede_id, consulta_publica)
```

- **Beneficio:** la lógica se prueba sin levantar Flask y las rutas quedan limitadas a traducir peticiones y respuestas.

## 3. Principios SOLID

### 3.1 S: responsabilidad única (cumplimiento parcial)

- **`AfterCommitEvents`** (`backend/app/core/application/events.py:7`) solo acumula, entrega y descarta eventos. No confirma transacciones ni publica.
- **`RepetirPedido`** (`backend/app/modules/pedidos/application/repetir.py:12`) coordina la lectura; la clasificación de líneas disponibles está en el dominio, en `backend/app/modules/pedidos/domain/repetir.py:63`.
- **Límite:** `SqlAlchemyOperacionesMenu` (`backend/app/modules/menu/infrastructure/repositories.py:20`), en un archivo de 290 líneas, reúne persistencia, caché, imágenes y auditoría. Tiene más de un motivo para cambiar.

### 3.2 O: abierto/cerrado (cumplimiento parcial)

- **Pasarela de cobro:** otro adaptador se incorpora como clase nueva y se selecciona con `PAGO_GATEWAY_CLASS`, sin editar `backend/app/modules/pagos/infrastructure/gateway.py:18`.
- **`SqlAlchemyPagosUnitOfWork`** (`backend/app/modules/pagos/infrastructure/uow.py:10`) extiende la unidad de trabajo común agregando su repositorio, sin modificar la clase base.
- **Límite:** el reembolso no usa esa configuración. `ReembolsoMercadoPago` se construye de forma fija en `backend/app/modules/pagos/reembolso_bootstrap.py:28`, así que cambiar de proveedor exige modificar código.

`backend/app/modules/pagos/infrastructure/uow.py`, líneas 17-19:

```python
    def __init__(self, session: Any, event_publisher: EventPublisher) -> None:
        super().__init__(session, event_publisher)
        self.pagos = SqlAlchemyRepositorioPagos(session)
```

### 3.3 L: sustitución de Liskov (cumple en los casos revisados)

- **Unidades de trabajo:** `SqlAlchemyPagosUnitOfWork` (`backend/app/modules/pagos/infrastructure/uow.py:10`) y `SqlAlchemyAtencionMesaUnitOfWork` (`backend/app/modules/atencion_mesa/infrastructure/uow.py:18`) agregan repositorios y no redefinen `commit`, `rollback`, `__enter__` ni `__exit__`; conservan el comportamiento transaccional de la base.
- **Reembolso:** `ReembolsoMercadoPago` (`backend/app/modules/pagos/infrastructure/reembolso_gateway.py:36`) y `ReembolsoSimulado` (`backend/app/modules/pagos/infrastructure/reembolso_gateway.py:106`) ofrecen la misma operación del puerto `backend/app/modules/pagos/application/reembolso.py:46` y devuelven `ResultadoPasarela`; el selector entrega cualquiera de los dos en `backend/app/modules/pagos/infrastructure/reembolso_gateway.py:121`.
- **Alcance:** esta conclusión sale de revisar el código citado. No es una verificación de todas las jerarquías del sistema.

`backend/app/modules/pagos/infrastructure/reembolso_gateway.py`, líneas 109-110:

```python
    def reembolsar_total(self, mp_payment_id: str, monto: Decimal, clave_idempotencia: str) -> ResultadoPasarela:
        return ResultadoPasarela(f"dev-refund-{secrets.token_hex(8)}", Decimal(str(monto)))
```

### 3.4 I: segregación de interfaces (cumplimiento parcial)

- **Pedidos:** `LecturaPedidoParaRepetir` (`backend/app/modules/pedidos/application/ports.py:15`) y `ConsultaProductosMenu` (`backend/app/modules/pedidos/application/ports.py:26`) declaran un método cada uno, justo lo que `RepetirPedido` necesita.
- **Menú:** `AlmacenamientoImagenes` (`backend/app/modules/menu/application/ports.py:45`) separa las dos operaciones de imágenes del resto.
- **Límite:** `OperacionesMenu` (`backend/app/modules/menu/application/ports.py:10`) agrupa 17 métodos de categorías, platillos, imágenes y caché. Además, `OperacionesPedidos` declara `backend/app/modules/pedidos/application/ports.py:53`, que admite cualquier nombre y debilita el contrato.

### 3.5 D: inversión de dependencias (cumplimiento parcial)

- **`RepetirPedido`** depende de dos protocolos (`backend/app/modules/pedidos/application/repetir.py:19`); las implementaciones se eligen en `backend/app/modules/pedidos/bootstrap.py:70`.
- **`SqlAlchemyUnitOfWork`** recibe un `EventPublisher` y la sesión por el constructor (`backend/app/core/infrastructure/sqlalchemy/uow.py:20`), no los crea.
- **Límite:** `SqlAlchemyOperacionesMenu` anota la caché con la clase concreta (`backend/app/modules/menu/infrastructure/repositories.py:30`) y el almacenamiento como `Any`. La unidad de trabajo operativa de Pagos importa la implementación de otro módulo (`backend/app/modules/pagos/infrastructure/workflow_uow.py:5`). Ambos casos están dentro de infraestructura.

`backend/app/modules/pedidos/application/repetir.py`, líneas 19-20:

```python
    pedidos: LecturaPedidoParaRepetir
    menu: ConsultaProductosMenu
```

## 4. Relación con las pruebas de arquitectura

El archivo `backend/tests/architecture/test_clean_dependencies.py` analiza los imports con AST, sin arrancar la aplicación.

| Prueba | Línea | Qué hace cumplir |
|---|---:|---|
| `test_capas_nuevas_respetan_la_regla_de_dependencia` | 119 | Aplica las reglas por capa a `core` y `modules`. |
| `test_dependencias_heredadas_estan_documentadas_y_solo_disminuyen` | 159 | Las dependencias directas heredadas deben coincidir con la lista de excepciones, que no puede crecer. |
| `test_rutas_heredadas_no_importan_modelos_ni_adaptadores_sin_excepcion` | 172 | `app/routes` no importa `app.models` ni `app.integrations` sin una excepción registrada. |

Reglas por capa, definidas en `_violations_for_clean_file` (`backend/tests/architecture/test_clean_dependencies.py:83`):

| Capa | No puede importar |
|---|---|
| `domain` | Frameworks (Flask, SQLAlchemy, Marshmallow, Redis, RQ, Socket.IO, Cloudinary, requests); `app.extensions`, `app.models`, `app.routes`, `app.services`, `app.integrations`; otras capas de `core`; nada de `app.modules` fuera del `domain` de su propio módulo. |
| `application` | Los mismos frameworks y paquetes exteriores; `infrastructure` ni `presentation`. |
| `infrastructure` | `presentation`. |
| `presentation` | Los paquetes exteriores citados, `app.core.infrastructure` ni la `infrastructure` de un módulo. |

La lista de excepciones está vacía y su máximo es cero (`backend/tests/architecture/legacy_exceptions.py:8`). Estas reglas respaldan sobre todo la inversión de dependencias; no comprueban por sí solas los otros cuatro principios.

**Límites de las pruebas:**

- Solo analizan imports absolutos (`backend/tests/architecture/test_clean_dependencies.py:44`): un import relativo hacia otra capa no se detectaría.
- No revisan los archivos `__init__.py` (`backend/tests/architecture/test_clean_dependencies.py:55`) ni los que están fuera de las cuatro capas, como los `bootstrap.py` que componen cada módulo.

## 5. Tabla resumen

| Patrón o principio | Archivo | Clase o función | Beneficio |
|---|---|---|---|
| Puerto y adaptador | `backend/app/modules/pagos/infrastructure/mercadopago_gateway.py` | `MercadoPagoPasarela` | Aísla al proveedor de pago |
| Fábrica por configuración | `backend/app/modules/pagos/infrastructure/gateway.py` | `crear_pasarela_configurada` (función) | Selecciona el adaptador sin editar la fábrica |
| Repositorio | `backend/app/modules/menu/infrastructure/repositories.py` | `SqlAlchemyOperacionesMenu` | Separa los casos de uso del ORM |
| Unidad de trabajo | `backend/app/core/infrastructure/sqlalchemy/uow.py` | `SqlAlchemyUnitOfWork` | Una transacción y eventos tras el commit |
| Observador | `backend/app/core/infrastructure/events.py` | `InProcessEventPublisher` | Reacciones desacopladas |
| Caso de uso | `backend/app/modules/pedidos/application/repetir.py` | `RepetirPedido` | Lógica comprobable sin Flask |
| S (parcial) | `backend/app/core/application/events.py` | `AfterCommitEvents` | Un solo motivo de cambio |
| O (parcial) | `backend/app/modules/pagos/infrastructure/uow.py` | `SqlAlchemyPagosUnitOfWork` | Extiende sin modificar la base |
| L (casos revisados) | `backend/app/modules/pagos/infrastructure/reembolso_gateway.py` | `ReembolsoSimulado` | Intercambiable con el adaptador real |
| I (parcial) | `backend/app/modules/pedidos/application/ports.py` | `ConsultaProductosMenu` | Contrato pequeño y específico |
| D (parcial) | `backend/app/modules/pedidos/application/repetir.py` | `RepetirPedido` | Depende de abstracciones |
