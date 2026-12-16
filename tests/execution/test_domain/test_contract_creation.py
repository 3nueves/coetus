"""Tests de los invariantes de creación del contrato."""
from datetime import datetime, timezone

import pytest

from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.entities.contract import Contract
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.exceptions.contract import (
    CyclicDependencyError,
    DuplicateArtifactOwnerError,
    DuplicateUnitError,
    EmptyContractError,
    EmptyCriterionError,
    InterfaceArtifactNotOwnedError,
    UnitAgentNotInTeamError,
    UnknownDependencyError,
    UnknownInterfaceUnitError,
)
from coetus.execution.domain.value_objects.artifact_status import FREE_STATUS, ArtifactStatus
from coetus.execution.domain.value_objects.interface_declaration import InterfaceDeclaration
from coetus.execution.domain.value_objects.unit_status import (
    PENDING_UNIT_STATUS,
    UnitStatus,
)
from coetus.shared.domain.exceptions import ValidationError


def _unit(
    unit_id: str,
    artifacts: list[str],
    depends_on: list[str] | None = None,
    criterion: str = "pasa el test",
    agent_id: str = "a1",
    title: str = "una unidad",
) -> Unit:
    """Construye una unidad del contrato con artefactos libres."""
    return Unit(
        id=unit_id,
        title=title,
        agent_id=agent_id,
        artifacts=[
            Artifact(path=path, unit_id=unit_id, status=ArtifactStatus(FREE_STATUS))
            for path in artifacts
        ],
        depends_on=list(depends_on or []),
        criterion=criterion,
        status=UnitStatus(PENDING_UNIT_STATUS),
    )


def _contract(
    units: list[Unit],
    interfaces: list[InterfaceDeclaration] | None = None,
    member_ids: list[str] | None = None,
) -> Contract:
    """Construye un contrato con las unidades e interfaces indicadas."""
    now = datetime.now(timezone.utc)
    return Contract(
        id="c1",
        task_id="t1",
        team_id="team-1",
        member_ids=list(member_ids or ["a1", "a2"]),
        units=units,
        interfaces=list(interfaces or []),
        handoff_log=[],
        created_at=now,
        updated_at=now,
    )


class TestContractCreation:
    def test_builds_a_valid_contract_with_free_artifacts_and_pending_units(self) -> None:
        """Un contrato válido nace con artefactos libres y unidades pendientes."""
        contract = _contract([_unit("u1", ["src/a.py"]), _unit("u2", ["src/b.py"], ["u1"])])

        assert [unit.id for unit in contract.units] == ["u1", "u2"]
        assert contract.units[0].artifacts[0].status.value == "libre"
        assert contract.units[0].status.value == "pendiente"
        assert contract.units[1].depends_on == ["u1"]
        assert contract.handoff_log == []

    def test_rejects_an_empty_contract(self) -> None:
        """Un contrato sin unidades no existe."""
        with pytest.raises(EmptyContractError):
            _contract([])

    def test_rejects_an_agent_outside_the_team(self) -> None:
        """El agente de una unidad debe pertenecer al equipo de la tarea."""
        with pytest.raises(UnitAgentNotInTeamError):
            _contract([_unit("u1", ["src/a.py"], agent_id="ajeno")])

    def test_rejects_an_artifact_with_more_than_one_owner(self) -> None:
        """Un artefacto no puede aparecer en dos unidades y se indica cuál."""
        with pytest.raises(DuplicateArtifactOwnerError) as exc_info:
            _contract([_unit("u1", ["src/a.py"]), _unit("u2", ["src/a.py"])])

        assert exc_info.value.path == "src/a.py"

    def test_rejects_a_duplicated_unit_id(self) -> None:
        """Dos unidades no pueden compartir identificador."""
        with pytest.raises(DuplicateUnitError):
            _contract([_unit("u1", ["src/a.py"]), _unit("u1", ["src/b.py"])])

    def test_rejects_an_empty_criterion(self) -> None:
        """El criterio de una unidad no puede estar vacío."""
        with pytest.raises(EmptyCriterionError):
            _contract([_unit("u1", ["src/a.py"], criterion="  ")])

    def test_rejects_an_unknown_dependency(self) -> None:
        """Una unidad no puede depender de un id que no está en el contrato."""
        with pytest.raises(UnknownDependencyError):
            _contract([_unit("u1", ["src/a.py"], depends_on=["fantasma"])])

    def test_rejects_a_self_reference(self) -> None:
        """Una unidad no puede depender de sí misma."""
        with pytest.raises(UnknownDependencyError):
            _contract([_unit("u1", ["src/a.py"], depends_on=["u1"])])

    def test_rejects_a_cycle(self) -> None:
        """Un ciclo de dependencias u1 → u2 → u1 se rechaza al crear."""
        with pytest.raises(CyclicDependencyError):
            _contract(
                [
                    _unit("u1", ["src/a.py"], depends_on=["u2"]),
                    _unit("u2", ["src/b.py"], depends_on=["u1"]),
                ]
            )

    def test_rejects_an_interface_to_an_unknown_unit(self) -> None:
        """Una interfaz debe referenciar unidades del contrato."""
        interface = InterfaceDeclaration(
            signature="create_user(email) -> UserId",
            produces="u1",
            consumes="fantasma",
        )
        with pytest.raises(UnknownInterfaceUnitError):
            _contract([_unit("u1", ["src/a.py"])], interfaces=[interface])

    def test_rejects_an_interface_that_produces_and_consumes_the_same_unit(self) -> None:
        """Una interfaz no puede producir y consumir la misma unidad."""
        with pytest.raises(ValidationError):
            InterfaceDeclaration(
                signature="create_user(email) -> UserId",
                produces="u1",
                consumes="u1",
            )


class TestInterfaceArtifactResolution:
    def test_resolves_an_empty_artifact_to_the_first_of_the_producing_unit(self) -> None:
        """Sin artefacto, la interfaz se resuelve al primero de la unidad que la produce."""
        interface = InterfaceDeclaration(
            signature="create_user(email) -> UserId",
            produces="u1",
            consumes="u2",
        )
        contract = _contract(
            [_unit("u1", ["src/a.py", "src/b.py"]), _unit("u2", ["src/c.py"], ["u1"])],
            interfaces=[interface],
        )

        assert contract.interfaces[0].artifact == "src/a.py"

    def test_keeps_an_explicit_artifact_of_the_producing_unit(self) -> None:
        """Un artefacto explícito y propio de la unidad productora se conserva."""
        interface = InterfaceDeclaration(
            signature="create_user(email) -> UserId",
            produces="u1",
            consumes="u2",
            artifact="src/b.py",
        )
        contract = _contract(
            [_unit("u1", ["src/a.py", "src/b.py"]), _unit("u2", ["src/c.py"], ["u1"])],
            interfaces=[interface],
        )

        assert contract.interfaces[0].artifact == "src/b.py"

    def test_rejects_an_artifact_of_another_unit(self) -> None:
        """Un artefacto que no es de la unidad productora rechaza el contrato."""
        interface = InterfaceDeclaration(
            signature="create_user(email) -> UserId",
            produces="u1",
            consumes="u2",
            artifact="src/c.py",
        )
        with pytest.raises(InterfaceArtifactNotOwnedError) as exc_info:
            _contract(
                [_unit("u1", ["src/a.py"]), _unit("u2", ["src/c.py"], ["u1"])],
                interfaces=[interface],
            )

        assert exc_info.value.unit_id == "u1"
        assert exc_info.value.path == "src/c.py"

    def test_rejects_an_unknown_producing_unit_before_the_artifact(self) -> None:
        """La unidad desconocida se comprueba antes que el artefacto ajeno."""
        interface = InterfaceDeclaration(
            signature="create_user(email) -> UserId",
            produces="u1",
            consumes="fantasma",
            artifact="src/ajeno.py",
        )
        with pytest.raises(UnknownInterfaceUnitError):
            _contract([_unit("u1", ["src/a.py"])], interfaces=[interface])

    def test_the_resolution_is_idempotent(self) -> None:
        """Reconstruir el contrato no cambia el artefacto ya resuelto."""
        interface = InterfaceDeclaration(
            signature="create_user(email) -> UserId",
            produces="u1",
            consumes="u2",
        )
        contract = _contract(
            [_unit("u1", ["src/a.py", "src/b.py"]), _unit("u2", ["src/c.py"], ["u1"])],
            interfaces=[interface],
        )

        rebuilt = Contract(
            id=contract.id,
            task_id=contract.task_id,
            team_id=contract.team_id,
            member_ids=list(contract.member_ids),
            units=contract.units,
            interfaces=list(contract.interfaces),
            handoff_log=list(contract.handoff_log),
            created_at=contract.created_at,
            updated_at=contract.updated_at,
        )

        assert [item.artifact for item in rebuilt.interfaces] == ["src/a.py"]
        assert rebuilt.interfaces[0].artifact == contract.interfaces[0].artifact

