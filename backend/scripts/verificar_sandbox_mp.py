"""Comprueba que el entorno local paga contra el sandbox de Mercado Pago y no con el mecanismo de simulación.

    python scripts/verificar_sandbox_mp.py previo          # antes de pagar
    python scripts/verificar_sandbox_mp.py pago            # el último pago en línea
    python scripts/verificar_sandbox_mp.py pago CODIGO     # el último pago de un pedido

Solo lectura: fija DB_NAME_OVERRIDE=raiz_andina_e2e, exige esa base con SELECT DATABASE(), no escribe en ella y a
Mercado Pago solo le hace consultas GET. No imprime credenciales, datos del pagador ni cadenas de conexión.
Termina con 0 si todo se cumple.
"""
import os
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

BASE_E2E = "raiz_andina_e2e"


def tipo_de_credencial(token) -> str:
    """Familia del token según su prefijo. Solo TEST- identifica por sí mismo una credencial de prueba."""
    if not token:
        return "AUSENTE"
    for prefijo in ("TEST-", "APP_USR-"):
        if token.startswith(prefijo):
            return prefijo
    return "DESCONOCIDO"


def evaluar_pago(*, mp_payment_id, monto_local, codigo_pedido, consulta) -> list[tuple[str, bool]]:
    """Controles que distinguen un pago del sandbox de uno simulado o real. `consulta` es el JSON del proveedor."""
    identificador = str(mp_payment_id or "")
    datos = consulta or {}
    try:
        mismo_monto = Decimal(str(datos.get("transaction_amount"))) == Decimal(str(monto_local))
    except InvalidOperation:
        mismo_monto = False
    return [
        ("El id no es de la simulación interna (prefijo dev-)", bool(identificador) and not identificador.startswith("dev-")),
        ("El id es numérico, como los de Mercado Pago", identificador.isdigit()),
        ("Mercado Pago reconoce el pago", str(datos.get("id") or "") == identificador != ""),
        ("Mercado Pago lo marca como prueba (live_mode = false)", datos.get("live_mode") is False),
        ("La referencia externa es el código del pedido", datos.get("external_reference") == codigo_pedido),
        ("El monto coincide", mismo_monto),
    ]


def _imprimir(controles) -> bool:
    for texto, correcto in controles:
        print(f"  [{'OK' if correcto else 'NO'}] {texto}")
    return all(correcto for _, correcto in controles)


def _consultar(ruta: str, token: str):
    import requests

    respuesta = requests.get(f"https://api.mercadopago.com{ruta}",
                             headers={"Authorization": f"Bearer {token}"}, timeout=15)
    try:
        cuerpo = respuesta.json()
    except ValueError:
        cuerpo = None
    return respuesta.status_code, cuerpo


def _previo(app) -> bool:
    from sqlalchemy import text

    from app.extensions import db
    from app.modules.pagos.infrastructure.gateway import obtener_pasarela_pago

    token = app.config.get("MP_ACCESS_TOKEN")
    tipo = tipo_de_credencial(token)
    pasarela = type(obtener_pasarela_pago()).__name__
    contar = lambda sql: db.session.execute(text(sql)).scalar()  # noqa: E731
    sedes = contar("SELECT COUNT(*) FROM sedes")
    productos = contar("SELECT COUNT(*) FROM productos")
    print(f"Base: {BASE_E2E} | sedes: {sedes} | productos: {productos}")
    print(f"Pasarela activa: {pasarela}")
    print(f"Tipo de Access Token: {tipo}")
    controles = [
        ("La pasarela es la real de Mercado Pago", pasarela == "MercadoPagoPasarela"),
        ("Hay Access Token configurado", tipo != "AUSENTE"),
        ("Hay catálogo para comprar", bool(sedes and productos)),
    ]
    if token:
        estado, _ = _consultar("/v1/payment_methods", token)
        print(f"Consulta a Mercado Pago: HTTP {estado}")
        controles.append(("Mercado Pago acepta el Access Token", estado == 200))
    if tipo == "APP_USR-":
        print("  AVISO: APP_USR- se usa en prueba y en producción. Paga solo con datos de prueba y confirma live_mode después.")
    return _imprimir(controles)


def _pago(app, codigo) -> bool:
    from app.models.pago import Pago
    from app.models.pedido import Pedido

    consulta_local = Pago.query.join(Pedido, Pedido.id == Pago.pedido_id).filter(Pago.canal == "ONLINE")
    if codigo:
        consulta_local = consulta_local.filter(Pedido.codigo == codigo)
    pago = consulta_local.order_by(Pago.id.desc()).first()
    if pago is None:
        print("No hay un pago en línea que verificar.")
        return False
    print(f"Pedido {pago.pedido.codigo} | método {pago.metodo} | pago local: {pago.estado} | "
          f"pedido: {pago.pedido.estado_pago}")
    token = app.config.get("MP_ACCESS_TOKEN")
    identificador = str(pago.mp_payment_id or "")
    datos = None
    if token and identificador.isdigit():
        estado, cuerpo = _consultar(f"/v1/payments/{identificador}", token)
        print(f"Consulta a Mercado Pago: HTTP {estado}")
        if estado == 200 and isinstance(cuerpo, dict):
            datos = cuerpo
            print(f"Mercado Pago: status={datos.get('status')} detalle={datos.get('status_detail')} "
                  f"live_mode={datos.get('live_mode')}")
    controles = evaluar_pago(mp_payment_id=identificador, monto_local=pago.monto,
                             codigo_pedido=pago.pedido.codigo, consulta=datos)
    controles.append(("Aprobado en Mercado Pago", (datos or {}).get("status") == "approved"))
    controles.append(("Confirmado en la aplicación", pago.estado == "CONFIRMADO"))
    return _imprimir(controles)


def main(argumentos) -> int:
    if not argumentos or argumentos[0] not in ("previo", "pago") or len(argumentos) > 2:
        print(__doc__)
        return 2
    if os.getenv("FLASK_ENV", "development") != "development":
        print("RESGUARDO: solo corre con la configuración de desarrollo.")
        return 2
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raiz = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(raiz))
    os.chdir(raiz)
    os.environ.update(DB_NAME_OVERRIDE=BASE_E2E, USE_FAKE_REDIS="1", SOCKETIO_MESSAGE_QUEUE="")
    try:
        from sqlalchemy import text

        from app import create_app
        from app.extensions import db

        app = create_app("development")
        with app.app_context():
            if db.session.execute(text("SELECT DATABASE()")).scalar() != BASE_E2E:
                print("RESGUARDO: la conexión no apunta a la base E2E exacta.")
                return 3
            correcto = _previo(app) if argumentos[0] == "previo" else _pago(app, argumentos[1] if argumentos[1:] else None)
            db.session.rollback()
    except Exception as error:  # noqa: BLE001 - el mensaje podría contener datos de conexión
        print(f"No se pudo completar la verificación ({type(error).__name__}).")
        return 4
    print("RESULTADO: CUMPLE" if correcto else "RESULTADO: NO CUMPLE")
    return 0 if correcto else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
