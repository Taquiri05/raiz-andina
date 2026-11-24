"""Pruebas de los adaptadores transversales de Clean Architecture."""
import pytest

from app.bootstrap import build_core_dependencies
from app.core.domain import DomainEvent
from app.core.infrastructure.sqlalchemy import SqlAlchemyUnitOfWork


class _SessionFalsa:
    def __init__(self) -> None:
        self.commits = 0
        self.rollbacks = 0

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1


class _PublicadorFalso:
    def __init__(self, session: _SessionFalsa, *, falla: bool = False) -> None:
        self.session = session
        self.falla = falla
        self.events: list[DomainEvent] = []

    def publish(self, event: DomainEvent) -> None:
        assert self.session.commits == 1
        self.events.append(event)
        if self.falla:
            raise RuntimeError("suscriptor caído")


def test_uow_publica_solo_despues_del_commit():
    session = _SessionFalsa()
    publicador = _PublicadorFalso(session)

    with SqlAlchemyUnitOfWork(session, publicador) as uow:
        uow.events.add(DomainEvent("pedido.creado", {"pedido_id": 1}))
        uow.commit()

    assert session.commits == 1
    assert session.rollbacks == 0
    assert [event.nombre for event in publicador.events] == ["pedido.creado"]


def test_uow_revierte_y_descarta_eventos_si_falla_el_caso_de_uso():
    session = _SessionFalsa()
    publicador = _PublicadorFalso(session)

    with pytest.raises(RuntimeError):
        with SqlAlchemyUnitOfWork(session, publicador) as uow:
            uow.events.add(DomainEvent("pedido.creado"))
            raise RuntimeError("regla fallida")

    assert session.commits == 0
    assert session.rollbacks == 1
    assert publicador.events == []


def test_fallo_del_publicador_no_revierte_un_commit_confirmado():
    session = _SessionFalsa()
    publicador = _PublicadorFalso(session, falla=True)

    with SqlAlchemyUnitOfWork(session, publicador) as uow:
        uow.events.add(DomainEvent("pago.confirmado"))
        uow.commit()

    assert session.commits == 1
    assert session.rollbacks == 0


def test_composition_root_entrega_dependencias_de_produccion():
    dependencies = build_core_dependencies()

    assert dependencies.clock.now().tzinfo is not None
    assert isinstance(
        dependencies.new_unit_of_work(_SessionFalsa()), SqlAlchemyUnitOfWork
    )
