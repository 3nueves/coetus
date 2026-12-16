"""Tests del caso de uso que lanza una ejecución, con repositorios falsos."""
import ast
import inspect
from datetime import datetime, timezone
from pathlib import Path

import pytest

from coetus.execution.application.commands.launch_execution import LaunchExecution
from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.entities.contract import Contract
from coetus.execution.domain.entities.execution import Execution
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.exceptions.contract import ContractNotFoundError
from coetus.execution.domain.exceptions.execution import InvalidWorkspacePathError
from coetus.execution.domain.value_objects.artifact_status import (
    FREE_STATUS,
    ArtifactStatus,
)
from coetus.execution.domain.value_objects.execution_status import PENDING_EXECUTION_STATUS
from coetus.execution.domain.value_objects.interface_declaration import InterfaceDeclaration
from coetus.execution.domain.value_objects.unit_status import (
    PENDING_UNIT_STATUS,
    UnitStatus,
)

MODULE = (
    Path(__file__).resolve().parents[3]
    / "src"
    / "coetus"
    / "execution"
    / "application"
    / "commands"
    / "launch_execution.py"
)
FORBIDDEN_IMPORTS = ("httpx", "requests", "aiohttp", "subprocess")


def _unit(unit_id: str, depends_on: list[str] | None = None) -> Unit:
    """Construye una unidad con un artefacto libre y sus dependencias."""
    return Unit(
        id=unit_id,
        title=f"unidad {unit_id}",
        agent_id=f"a-{unit_id}",
        artifacts=[
            Artifact(path=f"src/{unit_id}.py", unit_id=unit_id, status=ArtifactStatus(FREE_STATUS))
        ],
        depends_on=list(depends_on or []),
        criterion=f"criterio de {unit_id}",
        status=UnitStatus(PENDING_UNIT_STATUS),
    )


def _contract() -> Contract:
    """Contrato de tres unidades declaradas al revés de su orden de dependencias."""
    now = datetime.now(timezone.utc)
    return Contract(
        id="c1",
        task_id="t1",
        team_id="team-1",
        member_ids=["a-u1", "a-u2", "a-u3"],
        units=[_unit("u3", ["u2"]), _unit("u1"), _unit("u2", ["u1"])],
        interfaces=[
            InterfaceDeclaration(signature="saluda(nombre)", produces="u1", consumes="u2")
        ],
        handoff_log=[],
        created_at=now,
        updated_at=now,
    )


class FakeContractRepository:
    """Repositorio de contratos de prueba: solo sabe leer."""

    def __init__(self, contract: Contract | None = None) -> None:
        self.contract = contract
        self.reads: list[str] = []

    async def find_by_id(self, contract_id: str) -> Contract | None:
        """Devuelve el contrato prefijado si coincide el identificador."""
        self.reads.append(contract_id)
        if self.contract is None or self.contract.id != contract_id:
            return None
        return self.contract


class FakeExecutionRepository:
    """Repositorio de ejecuciones de prueba: solo sabe guardar."""

    def __init__(self) -> None:
        self.saved: list[Execution] = []

    async def save(self, execution: Execution) -> None:
        """Registra la ejecución persistida."""
        self.saved.append(execution)


def _use_case(
    contract: Contract | None,
    price_per_million_tokens: float = 0.0,
) -> tuple[LaunchExecution, FakeExecutionRepository]:
    """Construye el caso de uso con sus dos repositorios falsos."""
    executions = FakeExecutionRepository()
    return (
        LaunchExecution(
            contract_repository=FakeContractRepository(contract),
            execution_repository=executions,
            price_per_million_tokens=price_per_million_tokens,
        ),
        executions,
    )


class TestLaunchExecution:
    async def test_creates_a_pending_execution_with_the_plan_in_dependency_order(self) -> None:
        """El contrato existente produce una ejecución pendiente con su plan ordenado."""
        use_case, executions = _use_case(_contract())

        result = await use_case.execute("c1", "demo-calculadora")

        assert result.contract_id == "c1"
        assert result.workspace == "demo-calculadora"
        assert result.status == PENDING_EXECUTION_STATUS
        assert result.unit_ids == ["u1", "u2", "u3"]
        assert result.outcomes == []
        assert result.finished_at is None
        assert len(executions.saved) == 1
        assert executions.saved[0].unit_ids == ["u1", "u2", "u3"]

    async def test_the_plan_is_the_same_every_time(self) -> None:
        """El plan es determinista aunque el contrato se lea dos veces."""
        use_case, _ = _use_case(_contract())

        first = await use_case.execute("c1", "demo")
        second = await use_case.execute("c1", "demo")

        assert first.unit_ids == second.unit_ids
        assert first.execution_id != second.execution_id

    async def test_an_unknown_contract_is_not_persisted(self) -> None:
        """Un contrato inexistente lanza ContractNotFoundError y no guarda nada."""
        use_case, executions = _use_case(None)

        with pytest.raises(ContractNotFoundError):
            await use_case.execute("missing", "demo")

        assert executions.saved == []

    @pytest.mark.parametrize("workspace", ["", "   ", "/tmp/fuera", "../fuera"])
    async def test_an_invalid_workspace_is_not_persisted(self, workspace: str) -> None:
        """Un workspace vacío, absoluto o que escapa no crea ninguna ejecución."""
        use_case, executions = _use_case(_contract())

        with pytest.raises(InvalidWorkspacePathError):
            await use_case.execute("c1", workspace)

        assert executions.saved == []

    async def test_the_budget_starts_at_zero_with_a_price(self) -> None:
        """Al lanzar no se ha gastado nada: tokens a cero y coste 0.0 con precio."""
        use_case, _ = _use_case(_contract(), price_per_million_tokens=3.0)

        result = await use_case.execute("c1", "demo")

        assert result.tokens.total == 0
        assert result.estimated_cost == 0.0

    async def test_the_budget_carries_no_cost_without_a_price(self) -> None:
        """Sin precio configurado el lanzamiento informa de los tokens pero no del coste."""
        use_case, _ = _use_case(_contract())

        result = await use_case.execute("c1", "demo")

        assert result.tokens.total == 0
        assert result.estimated_cost is None


class TestLaunchExecutionScope:
    def test_does_not_need_an_event_bus(self) -> None:
        """Lanzar no publica ningún evento: el catálogo de execution es cerrado."""
        parameters = set(inspect.signature(LaunchExecution.__init__).parameters)

        assert parameters == {
            "self",
            "contract_repository",
            "execution_repository",
            "price_per_million_tokens",
        }

    def test_does_not_import_network_or_processes(self) -> None:
        """El caso de uso no sale a la red ni lanza procesos."""
        tree = ast.parse(MODULE.read_text(encoding="utf-8"))
        imported: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.append(node.module)

        assert [name for name in imported if name.split(".")[0] in FORBIDDEN_IMPORTS] == []
