"""Wrapper de integración con la API de Mercado Pago (RF-PAG-01/02).

Reemplaza a `culqi.py` (Paso 6b, migración Culqi -> Mercado Pago). Todavía
no hay cuenta ni llaves reales de Mercado Pago, así que `MP_ACCESS_TOKEN` /
`MP_PUBLIC_KEY` / `MP_WEBHOOK_SECRET` son opcionales en `config.py` y la app
arranca igual sin ellas. Este módulo solo falla, con
`MercadoPagoNoConfigurado`, en el momento en que de verdad se intenta llamar
a la API sin Access Token configurado (mismo patrón que `CulqiNoConfigurado`
antes).

A diferencia de Culqi (que separaba "cargos" de "órdenes" porque usaba dos
recursos de API distintos), Mercado Pago usa un único recurso,
`/v1/payments`, tanto para tarjeta y Yape (tokenizados por el Payment Brick)
como para PagoEfectivo (que no se tokeniza, solo indica `payment_method_id`
y queda pendiente hasta que el cliente paga en un agente) — ver la nota de
diseño en database.md §3.5. Por eso acá hay una sola función `crear_pago`,
no `crear_cargo`/`crear_orden`.

Las funciones son delgadas a propósito: arman el payload, llaman a Mercado
Pago vía `requests`, y devuelven un dict normalizado. La lógica de negocio
(validar el monto, guardar en `pagos`, la transacción de confirmación,
Socket.IO...) vive en `app.services.pago_service`, no aquí.

NOTA para cuando existan llaves reales: el mapeo de `status`/`status_detail`
de la respuesta de pagos, y el formato del manifiesto de `x-signature`
(`id:{data.id};request-id:{x-request-id};ts:{ts};`), están hechos según la
documentación pública de Mercado Pago (API de Payments y Webhooks), pero no
se han podido validar contra una cuenta real — conviene revisarlo con la
primera integración de verdad antes de ir a producción.
"""
import hashlib
import hmac
import uuid
from datetime import datetime, timezone
from urllib.parse import urlencode, urlsplit
from typing import Optional

import requests
from flask import current_app

from app.modules.pagos.application.ports import (
    PagoGateway as PasarelaPago,
    PagoGatewayError as PasarelaPagoError,
    PagoGatewayNoConfigurada as PasarelaPagoNoConfigurada,
)

BASE_URL = "https://api.mercadopago.com"
TIMEOUT_SEGUNDOS = 10

# RF-PAG-01: Mercado Pago Perú no soporta Plin (a diferencia de Culqi).
METODOS_PAGO = {"TARJETA", "YAPE", "PAGOEFECTIVO"}

# Estados de pago que Mercado Pago documenta como éxito/rechazo definitivo.
# "pending"/"in_process"/"authorized" quedan como `exitoso=None` (ej.
# PagoEfectivo esperando que el cliente pague en un agente).
_ESTADOS_EXITO = {"approved"}
_ESTADOS_FALLO = {"rejected", "cancelled"}


class MercadoPagoNoConfigurado(PasarelaPagoNoConfigurada):
    """Falta el Access Token de Mercado Pago para poder llamar a su API."""


class MercadoPagoError(PasarelaPagoError):
    """Error de red/HTTP al hablar con Mercado Pago (no un rechazo de negocio)."""


def _access_token() -> str:
    llave = current_app.config.get("MP_ACCESS_TOKEN")
    if not llave:
        raise MercadoPagoNoConfigurado(
            "MP_ACCESS_TOKEN no está configurado. Agrega las llaves de Mercado "
            "Pago a las variables de entorno para poder cobrar o verificar pagos "
            "(ver backend/.env.example)."
        )
    return llave


def _headers() -> dict:
    return {"Authorization": f"Bearer {_access_token()}", "Content-Type": "application/json"}


def _post(path: str, body: dict, clave: str) -> requests.Response:
    headers = {**_headers(), "X-Idempotency-Key": clave}
    try:
        respuesta = requests.post(f"{BASE_URL}{path}", json=body, headers=headers, timeout=TIMEOUT_SEGUNDOS)
    except requests.RequestException as error:
        raise MercadoPagoError("No se recibió respuesta de Mercado Pago.") from error
    if respuesta.status_code >= 500 or respuesta.status_code in (408, 409, 425, 429):
        raise MercadoPagoError("Mercado Pago no confirmó el resultado de la solicitud.")
    return respuesta


def _get(path: str) -> requests.Response:
    try:
        return requests.get(f"{BASE_URL}{path}", headers=_headers(), timeout=TIMEOUT_SEGUNDOS)
    except requests.RequestException as e:
        raise MercadoPagoError(f"No se pudo contactar a Mercado Pago: {e}") from e


def crear_pago(
    *,
    monto,
    metodo: str,
    token_o_dato: Optional[dict],
    descripcion: str,
    referencia_externa: str,
    email: str,
    intento_id: int | None = None,
) -> dict:
    """
    Crea un pago en Mercado Pago (API de Payments clásica, POST
    /v1/payments — no la API de Orders, ver raiz-andina-estado-proyecto.md).
    `token_o_dato` trae los campos propios del método que arma el Payment
    Brick del frontend (ej. `token`/`payment_method_id`/`installments` para
    tarjeta; solo `payment_method_id` para PagoEfectivo, que no se
    tokeniza) — se pasan tal cual en el body, sin interpretarlos acá.
    Retorna {"id", "exitoso", "codigo_error", "instrucciones"}.

    `token_o_dato` se spreadea PRIMERO y `transaction_amount`/`description`/
    `external_reference`/`payer.email` se fijan DESPUÉS a propósito (RN de
    integridad del monto): el Payment Brick del frontend arma su propio
    `formData` con `transaction_amount`/`payer` incluidos, y si esas claves
    del cliente pisaran las nuestras, un cliente malicioso podría cobrar un
    monto distinto al de `pedidos.total` sin tocar la validación de
    `pago_service.crear_intento_pago`. Sí se conserva `payer.identification`
    si el Brick la trae (mejora la tasa de aprobación en LatAm), pero nunca
    el email del cliente.
    """
    datos = token_o_dato if isinstance(token_o_dato, dict) else {}
    permitidos = {"token", "payment_method_id", "installments", "issuer_id"}
    datos_extra = {clave: datos[clave] for clave in permitidos if clave in datos}
    if metodo == "PAGOEFECTIVO":
        datos_extra = {"payment_method_id": "pagoefectivo_atm"}
    elif metodo == "YAPE":
        datos_extra["payment_method_id"] = "yape"
    payer_cliente = datos.get("payer")
    identificacion = payer_cliente.get("identification") if isinstance(payer_cliente, dict) else None
    body = {
        **datos_extra,
        "transaction_amount": float(monto),
        "description": descripcion,
        "external_reference": referencia_externa,
        "payer": {"email": email},
    }
    if isinstance(identificacion, dict):
        body["payer"]["identification"] = identificacion
    if intento_id is not None:
        body["metadata"] = {"raiz_intento_id": str(intento_id)}
    clave = (uuid.uuid5(uuid.NAMESPACE_URL, f"raiz-andina/pagos/{referencia_externa}/{intento_id}")
             if intento_id is not None else uuid.uuid4())
    return _normalizar_pago(_post("/v1/payments", body, str(clave)))


def buscar_intento(codigo: str, intento_id: int) -> dict | None:
    query = urlencode({"external_reference": codigo, "limit": 50})
    respuesta = _get(f"/v1/payments/search?{query}")
    if respuesta.status_code != 200:
        raise MercadoPagoError("No se pudo recuperar el intento de pago.")
    datos = _cuerpo_json(respuesta)
    candidatos = [
        pago["id"] for pago in datos.get("results", [])
        if pago.get("id") is not None and pago.get("external_reference") == codigo
        and str((pago.get("metadata") or {}).get("raiz_intento_id")) == str(intento_id)
    ]
    return consultar_pago(candidatos[0]) if len(candidatos) == 1 else None



def consultar_pago(payment_id) -> dict:
    """Consulta un pago por id (GET /v1/payments/{id}) — verificación de autenticidad del webhook (ESC-11)."""
    respuesta = _get(f"/v1/payments/{payment_id}")
    return _normalizar_pago(respuesta, es_consulta=True)


def _cuerpo_json(respuesta: requests.Response) -> dict:
    try:
        return respuesta.json() if respuesta.content else {}
    except ValueError:
        return {}


def _instrucciones_pago(datos: dict) -> Optional[dict]:
    """
    PagoEfectivo (RF-PAG-01): mientras el pago queda `pending`, Mercado Pago
    devuelve la URL/CIP para pagar en un agente dentro de
    `transaction_details`. No se persiste en `pagos` (ni database.md ni el
    modelo `Pago` tienen columnas para esto — RNF-09, minimizar lo que se
    guarda del proveedor): se devuelve tal cual en la respuesta HTTP de
    `POST /pedidos/:id/pagos` para que el frontend la muestre una sola vez.
    """
    detalles = datos.get("transaction_details") or {}
    url = detalles.get("external_resource_url")
    vencimiento = datos.get("date_of_expiration")
    if vencimiento:
        try:
            fecha = datetime.fromisoformat(vencimiento)
            if fecha.tzinfo is None or fecha <= datetime.now(timezone.utc):
                return None
        except (TypeError, ValueError):
            return None
    if not isinstance(url, str):
        return None
    try:
        recurso = urlsplit(url)
        host = recurso.hostname or ""
        permitidos = ("mercadopago.com.pe", "mercadopago.com", "pagoefectivo.pe")
        if (recurso.scheme != "https" or recurso.username or recurso.password or recurso.port not in (None, 443)
                or not any(host == dominio or host.endswith("." + dominio) for dominio in permitidos)):
            return None
    except ValueError:
        return None
    return {"url": url, "referencia": detalles.get("payment_method_reference_id"), "vencimiento": vencimiento}



def _normalizar_pago(respuesta: requests.Response, es_consulta: bool = False) -> dict:
    if respuesta.status_code == 404 and es_consulta:
        return {"encontrado": False, "id": None, "exitoso": None, "codigo_error": None, "instrucciones": None}

    if es_consulta and respuesta.status_code >= 400:
        # Un 401, 429 o 5xx al consultar no dice nada del pago: nunca se interpreta como rechazo.
        raise MercadoPagoError(f"Mercado Pago respondió {respuesta.status_code} al consultar el pago.")

    datos = _cuerpo_json(respuesta)

    if respuesta.status_code >= 400:
        return {
            "encontrado": False,
            "id": datos.get("id"),
            "exitoso": False,
            "codigo_error": _mensaje_error(datos),
            "instrucciones": None,
        }

    estado = datos.get("status")
    exitoso: Optional[bool]
    if estado in _ESTADOS_EXITO:
        exitoso = True
    elif estado in _ESTADOS_FALLO:
        exitoso = False
    else:
        exitoso = None  # "pending"/"in_process"/"authorized": aún no se resuelve.

    return {
        "encontrado": True,
        "id": datos.get("id"),
        "exitoso": exitoso,
        "codigo_error": datos.get("status_detail") if exitoso is False else None,
        "instrucciones": _instrucciones_pago(datos) if exitoso is None else None,
        **({
            "identidad": {
                "pedido": datos.get("external_reference"),
                "monto": datos.get("transaction_amount"),
                "moneda": datos.get("currency_id"),
                "intento": (datos.get("metadata") or {}).get("raiz_intento_id"),
            },
        } if es_consulta else {}),
    }


def _mensaje_error(datos: dict) -> str:
    return datos.get("message") or datos.get("status_detail") or datos.get("error") or "error_mercadopago"


def _webhook_secret() -> Optional[str]:
    return current_app.config.get("MP_WEBHOOK_SECRET")


def _parsear_firma(x_signature: str) -> dict:
    """"ts=123,v1=abc" -> {"ts": "123", "v1": "abc"}."""
    partes = {}
    for trozo in (x_signature or "").split(","):
        if "=" in trozo:
            clave, _, valor = trozo.partition("=")
            partes[clave.strip()] = valor.strip()
    return partes


def verificar_firma_webhook(*, x_signature: Optional[str], x_request_id: Optional[str], data_id) -> bool:
    """
    Verifica la cabecera `x-signature` de una notificación de webhook
    (ESC-11), formato `ts=...,v1=...`. El manifiesto firmado es
    `id:{data.id};request-id:{x-request-id};ts:{ts};`, HMAC-SHA256 con
    `MP_WEBHOOK_SECRET`; como en el validador del SDK oficial, el par
    `request-id` se omite si la cabecera no llegó. Sin secreto configurado,
    sin cabecera, o sin `data_id`, no se puede validar — falla cerrado
    (devuelve `False`), nunca acepta a ciegas. No se aplica tolerancia sobre
    `ts`: la repetición de un aviso es inocua porque el estado se consulta al
    proveedor y la confirmación es idempotente.
    """
    secreto = _webhook_secret()
    if not secreto or not x_signature or not data_id:
        return False

    partes = _parsear_firma(x_signature)
    ts, v1 = partes.get("ts"), partes.get("v1")
    if not ts or not v1:
        return False

    solicitud = f"request-id:{x_request_id};" if x_request_id else ""
    manifiesto = f"id:{data_id};{solicitud}ts:{ts};"
    firma_calculada = hmac.new(secreto.encode(), manifiesto.encode(), hashlib.sha256).hexdigest()
    # En bytes: compare_digest lanza TypeError ante texto con caracteres fuera de ASCII.
    return hmac.compare_digest(firma_calculada.encode(), v1.encode("utf-8", "replace"))


class MercadoPagoPasarela(PasarelaPago):
    """Adaptador del contrato interno hacia las funciones Mercado Pago."""

    def crear_pago(
        self,
        *,
        monto,
        metodo: str,
        token_o_dato: Optional[dict],
        descripcion: str,
        referencia_externa: str,
        email: str,
        intento_id: int | None = None,
    ) -> dict:
        return crear_pago(
            monto=monto,
            metodo=metodo,
            token_o_dato=token_o_dato,
            descripcion=descripcion,
            referencia_externa=referencia_externa,
            email=email,
            intento_id=intento_id,
        )

    def buscar_intento(self, codigo: str, intento_id: int) -> dict | None:
        return buscar_intento(codigo, intento_id)

    def consultar_pago(self, payment_id: str) -> dict:
        return consultar_pago(payment_id)

    def verificar_webhook(
        self,
        *,
        x_signature: Optional[str],
        x_request_id: Optional[str],
        data_id: str,
    ) -> bool:
        return verificar_firma_webhook(
            x_signature=x_signature,
            x_request_id=x_request_id,
            data_id=data_id,
        )
