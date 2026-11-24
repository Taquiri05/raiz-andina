"""Pruebas de contratos puros de la capa de aplicación."""
from app.core.application import AfterCommitEvents
from app.core.domain import DomainEvent


def test_buffer_post_commit_respeta_orden_y_se_vacia_al_drenar():
    buffer = AfterCommitEvents()
    primero = DomainEvent("pedido.creado", {"pedido_id": 1})
    segundo = DomainEvent("pago.confirmado", {"pago_id": 2})

    buffer.add(primero)
    buffer.extend((segundo,))

    assert buffer.drain() == (primero, segundo)
    assert buffer.drain() == ()


def test_buffer_post_commit_descarta_eventos_al_revertir():
    buffer = AfterCommitEvents()
    buffer.add(DomainEvent("pedido.cancelado"))

    buffer.discard()

    assert buffer.drain() == ()
