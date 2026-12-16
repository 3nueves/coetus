"""Tests de las transiciones del registro: reservar y entregar."""
from datetime import datetime, timezone

import pytest

from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.entities.contract import Contract
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.exceptions.contract import (
    ArtifactAlreadyReservedError,
    ArtifactNotOwnedError,
    UnitAlreadyDeliveredError,
    UnitNotFoundError,
    UnitNotReservedError,
)
from coetus.execution.domain.value_objects.artifact_status import FREE_STATUS, ArtifactStatus
from coetus.execution.domain.value_objects.interface_declaration import InterfaceDeclaration
from coetus.execution.domain.value_objects.unit_status import (
    PENDING_UNIT_STATUS,
    UnitStatus,
)


def _unit(
    unit_id: str,
    artifacts: list[str],
    depends_on: list[str] | None = None,
    agent_id: str = "a1",
) -> Unit:
    """Construye una unidad del contrato con artefactos libres."""
    return Unit(
        id=unit_id,
        title=f"unidad {unit_id}",
        agent_id=agent_id,
        artifacts=[
            Artifact(path=path, unit_id=unit_id, status=ArtifactStatus(FREE_STATUS))
            for path in artifacts
        ],
        depends_on=list(depends_on or []),
        criterion="pasa el test",
        status=UnitStatus(PENDING_UNIT_STATUS),
    )


def _contract() -> Contract:
    """Contrato de dos unidades con una interfaz declarada."""
    now = datetime.now(timezone.utc)
    return Contract(
        id="c1",
        task_id="t1",
        team_id="team-1",
        member_ids=["a1", "a2"],
        units=[
            _unit("u1", ["src/a.py", "tests/test_a.py"], agent_id="a1"),
            _unit("u2", ["src/b.py"], depends_on=["u1"], agent_id="a2"),
        ],
        interfaces=[
            InterfaceDeclaration(
                signature="create_user(email) -> UserId",
                produces="u1",
                consumes="u2",
            )
        ],
        handoff_log=[],
        created_at=now,
        updated_at=now,
    )


def _structure(contract: Contract) -> dict:
    """Fotografía lo que el contrato declara y nunca debe cambiar."""
    return {
        "units": [
            (
                unit.id,
                unit.title,
                unit.agent_id,
                [artifact.path for artifact in unit.artifacts],
                list(unit.depends_on),
                unit.criterion,
            )
            for unit in contract.units
        ],
        "interfaces": [
            (interface.signature, interface.produces, interface.consumes)
            for interface in contract.interfaces
        ],
    }


class TestReserveArtifact:
    def test_reserves_an_owned_artifact(self) -> None:
        """Reservar lo propio lo deja reservado y lo devuelve."""
        contract = _contract()

        artifact = contract.reserve_artifact("u1", "src/a.py")

        assert artifact.status.value == "reservado"
        assert contract.find_unit("u1").artifact("src/a.py").status.value == "reservado"

    def test_rejects_an_artifact_owned_by_another_unit(self) -> None:
        """Reservar el artefacto de otra unidad se rechaza sin tocar estado."""
        contract = _contract()

        with pytest.raises(ArtifactNotOwnedError):
            contract.reserve_artifact("u2", "src/a.py")

        assert contract.find_unit("u1").artifact("src/a.py").status.value == "libre"
        assert contract.find_unit("u2").artifact("src/b.py").status.value == "libre"

    def test_rejects_reserving_the_same_artifact_twice(self) -> None:
        """Reservar dos veces el mismo artefacto se rechaza."""
        contract = _contract()
        contract.reserve_artifact("u1", "src/a.py")

        with pytest.raises(ArtifactAlreadyReservedError):
            contract.reserve_artifact("u1", "src/a.py")

    def test_assert_can_write_accepts_the_owner_and_rejects_the_rest(self) -> None:
        """La comprobación pura acepta lo propio y rechaza lo ajeno sin tocar estado."""
        contract = _contract()

        contract.assert_can_write("u1", "src/a.py")

        with pytest.raises(ArtifactNotOwnedError):
            contract.assert_can_write("u2", "src/a.py")
        with pytest.raises(UnitNotFoundError):
            contract.assert_can_write("fantasma", "src/a.py")
        assert contract.find_unit("u1").artifact("src/a.py").status.value == "libre"


class TestDeliverUnit:
    def test_delivers_a_reserved_unit(self) -> None:
        """Entregar deja la unidad y sus artefactos entregados y añade una línea."""
        contract = _contract()
        contract.reserve_artifact("u1", "src/a.py")
        contract.reserve_artifact("u1", "tests/test_a.py")

        line = contract.deliver_unit("u1")

        unit = contract.find_unit("u1")
        assert unit.status.value == "entregada"
        assert all(artifact.status.value == "entregado" for artifact in unit.artifacts)
        assert line == (
            "u1 entregada por a1: src/a.py, tests/test_a.py"
        )
        assert contract.handoff_log == [line]

    def test_rejects_delivering_a_unit_without_reserving(self) -> None:
        """No se entrega una unidad con artefactos sin reservar."""
        contract = _contract()

        with pytest.raises(UnitNotReservedError):
            contract.deliver_unit("u1")

        assert contract.find_unit("u1").status.value == "pendiente"
        assert contract.find_unit("u1").artifact("src/a.py").status.value == "libre"
        assert contract.handoff_log == []

    def test_rejects_delivering_a_unit_twice(self) -> None:
        """No se entrega dos veces la misma unidad."""
        contract = _contract()
        contract.reserve_artifact("u1", "src/a.py")
        contract.reserve_artifact("u1", "tests/test_a.py")
        contract.deliver_unit("u1")

        with pytest.raises(UnitAlreadyDeliveredError):
            contract.deliver_unit("u1")

        assert len(contract.handoff_log) == 1

    def test_keeps_the_declared_structure_after_transitions(self) -> None:
        """Tras las transiciones, unidades e interfaces son las de la creación."""
        contract = _contract()
        before = _structure(contract)

        contract.reserve_artifact("u1", "src/a.py")
        contract.reserve_artifact("u1", "tests/test_a.py")
        contract.deliver_unit("u1")
        contract.reserve_artifact("u2", "src/b.py")

        assert _structure(contract) == before


class TestReleaseReservedArtifacts:
    def test_releases_the_reserved_artifacts_of_a_not_delivered_unit(self) -> None:
        """Los reservados de una unidad no entregada vuelven a libre."""
        contract = _contract()
        contract.reserve_artifact("u1", "src/a.py")
        contract.reserve_artifact("u1", "tests/test_a.py")

        lines = contract.release_reserved_artifacts()

        unit = contract.find_unit("u1")
        assert all(artifact.status.value == "libre" for artifact in unit.artifacts)
        assert lines == ["u1 liberada: src/a.py, tests/test_a.py"]

    def test_does_not_touch_the_artifacts_of_a_delivered_unit(self) -> None:
        """Los artefactos de una unidad entregada no se tocan al liberar."""
        contract = _contract()
        contract.reserve_artifact("u1", "src/a.py")
        contract.reserve_artifact("u1", "tests/test_a.py")
        contract.deliver_unit("u1")
        contract.reserve_artifact("u2", "src/b.py")

        lines = contract.release_reserved_artifacts()

        delivered = contract.find_unit("u1")
        assert delivered.status.value == "entregada"
        assert all(artifact.status.value == "entregado" for artifact in delivered.artifacts)
        assert lines == ["u2 liberada: src/b.py"]
        assert contract.handoff_log == [
            "u1 entregada por a1: src/a.py, tests/test_a.py",
            "u2 liberada: src/b.py",
        ]

    def test_adds_one_line_per_unit_to_the_handoff(self) -> None:
        """La liberación añade una línea por unidad, no por artefacto."""
        contract = _contract()
        contract.reserve_artifact("u1", "src/a.py")
        contract.reserve_artifact("u1", "tests/test_a.py")
        contract.reserve_artifact("u2", "src/b.py")

        lines = contract.release_reserved_artifacts()

        assert lines == [
            "u1 liberada: src/a.py, tests/test_a.py",
            "u2 liberada: src/b.py",
        ]
        assert contract.handoff_log == lines

    def test_returns_nothing_and_writes_nothing_without_reservations(self) -> None:
        """Sin reservas no hay líneas ni cambios en el handoff."""
        contract = _contract()

        assert contract.release_reserved_artifacts() == []
        assert contract.handoff_log == []

    def test_keeps_the_owner_and_the_declared_structure(self) -> None:
        """Liberar no cambia el dueño del artefacto ni lo declarado."""
        contract = _contract()
        before = _structure(contract)
        contract.reserve_artifact("u1", "src/a.py")

        contract.release_reserved_artifacts()

        unit = contract.find_unit("u1")
        assert unit.artifact("src/a.py").unit_id == "u1"
        assert unit.artifact_paths() == ["src/a.py", "tests/test_a.py"]
        assert _structure(contract) == before

    def test_releasing_twice_only_writes_once(self) -> None:
        """Liberar dos veces no duplica la línea: la segunda no encuentra reservas."""
        contract = _contract()
        contract.reserve_artifact("u1", "src/a.py")

        first = contract.release_reserved_artifacts()
        second = contract.release_reserved_artifacts()

        assert first == ["u1 liberada: src/a.py"]
        assert second == []
        assert contract.handoff_log == first
