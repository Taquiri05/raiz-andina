"""Comprueba que un evento Socket.IO cruza dos réplicas vía Redis.

Requiere el perfil `socketio-multireplica` de docker-compose y datos semilla.
El cliente se conecta a la primera réplica; el cambio de estado se ejecuta en
la segunda. El script falla si el evento no llega a la primera en 10 segundos.
"""
import os
import sys
import threading

import requests
import socketio


SOCKET_1 = os.getenv("SOCKETIO_REPLICA_1", "http://localhost:5000")
API_1 = os.getenv("API_REPLICA_1", f"{SOCKET_1.rstrip('/')}/api")
API_2 = os.getenv("API_REPLICA_2", "http://localhost:5001/api")
ADMIN_EMAIL = os.getenv("SOCKETIO_TEST_ADMIN_EMAIL", "admin.sede1@raizandina.pe")
ADMIN_PASSWORD = os.getenv("SOCKETIO_TEST_ADMIN_PASSWORD", "AdminSede123!")


def _respuesta(respuesta: requests.Response) -> dict:
    if respuesta.ok:
        return respuesta.json()
    raise RuntimeError(f"{respuesta.request.method} {respuesta.url}: {respuesta.status_code} {respuesta.text}")


def main() -> int:
    productos = _respuesta(requests.get(f"{API_1}/platillos?sede_id=1", timeout=10))
    if not productos:
        raise RuntimeError("No hay productos en sede 1. Ejecuta primero el perfil seed.")

    pedido = _respuesta(
        requests.post(
            f"{API_1}/pedidos",
            json={
                "sede_id": 1,
                "modalidad": "RECOJO",
                "items": [{"producto_id": productos[0]["id"], "cantidad": 1}],
                "invitado_nombre": "Prueba multi-réplica",
                "invitado_telefono": "987654321",
                "invitado_email": "multireplica@prueba.local",
            },
            timeout=10,
        )
    )

    recibido = threading.Event()
    cliente = socketio.Client(reconnection=False)

    @cliente.on("pedido_actualizado")
    def pedido_actualizado(payload):
        if payload.get("pedido_id") == pedido["id"] and payload.get("estado") == "CANCELADO":
            recibido.set()

    try:
        cliente.connect(
            SOCKET_1,
            auth={
                "pedido_codigo": pedido["codigo"],
                "seguimiento_token": pedido["token_seguimiento"],
            },
            transports=["websocket"],
            wait_timeout=10,
        )
        cliente.emit("seguir_pedido", {"pedido_id": pedido["id"]})
        cliente.sleep(0.3)

        sesion = _respuesta(
            requests.post(
                f"{API_2}/auth/login",
                json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
                timeout=10,
            )
        )
        _respuesta(
            requests.patch(
                f"{API_2}/pedidos/{pedido['id']}/estado",
                headers={"Authorization": f"Bearer {sesion['access_token']}"},
                json={"estado": "CANCELADO"},
                timeout=10,
            )
        )

        if not recibido.wait(10):
            raise RuntimeError("No llegó el evento desde la segunda réplica en 10 segundos.")
        print("OK: pedido_actualizado cruzó de la réplica 2 a la réplica 1 mediante Redis.")
        return 0
    finally:
        if cliente.connected:
            cliente.disconnect()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
