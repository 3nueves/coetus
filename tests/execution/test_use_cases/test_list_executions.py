"""Tests de la query que lista las ejecuciones recientes, con un fake del puerto."""
from datetime import datetime, timezone

from coetus.execution.application.interfaces.execution_repository import ExecutionRepository
from coetus.execution.application.queries.list_executions import (
    DEFAULT_LIMIT,
    MAX_LIMIT,
    MIN_LIMIT,
    ListExecutions,
)
from coetus.execution.domain.entities.execution import Execution
from coetus.execution.domain.entities.unit_outcome import UnitOutcome
from coetus.execution.domain.value_objects.execution_status import (
    COMPLETED_EXECUTION_STATUS,
    RUNNING_EXECUTION_STATUS,
    ExecutionStatus,
)
from coetus.execution.domain.value_objects.unit_attempt import (
    ORIGINAL_ATTEMPT,
    RETRY_WITH_CONTEXT,
    UnitAttempt,
)
from coetus.execution.domain.value_objects.workspace_path import WorkspacePath
from coetus.shared.domain.token_usage import TokenUsage


def _attempt(
    level: str,
    passed: bool,
    usage: TokenUsage | None = None,
) -> UnitAttempt:
    """Intento de una unidad con su nivel, su veredicto y su uso."""
    return UnitAttempt(
        level=level,
        agent_id="a1",
        passed=passed,
        reason=None if passed else "el criterio de la unidad falló",
        criterion_log="todo verde" if passed else "1 failed",
        usage=usage if usage is not None else TokenUsage.zero(),
    )


def _delivered_execution() -> Execution:
    """Ejecución completada con dos unidades entregadas y sus intentos."""
    now = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
    return Execution(
        id="e1",
        contract_id="c1",
        workspace=WorkspacePath("demo"),
        status=ExecutionStatus(COMPLETED_EXECUTION_STATUS),
        unit_ids=["u1", "u2"],
        outcomes=[
            UnitOutcome.delivered(
                "u1",
                "todo verde",
                [_attempt(ORIGINAL_ATTEMPT, True, TokenUsage(1200, 300))],
            ),
            UnitOutcome.delivered(
                "u2",
                "todo verde",
                [
                    _attempt(ORIGINAL_ATTEMPT, False, TokenUsage(200, 100)),
                    _attempt(RETRY_WITH_CONTEXT, True, TokenUsage(100, 50)),
                ],
            ),
        ],
        created_at=now,
        updated_at=now,
        finished_at=now,
        tokens_spent=TokenUsage(1500, 450),
    )


def _running_execution() -> Execution:
    """Ejecución en curso con un solo resultado parcial."""
    now = datetime(2026, 1, 1, 9, 0, 0, tzinfo=timezone.utc)
    return Execution(
        id="e2",
        contract_id="c2",
        workspace=WorkspacePath("demo-2"),
        status=ExecutionStatus(RUNNING_EXECUTION_STATUS),
        unit_ids=["u3", "u4"],
        outcomes=[UnitOutcome.delivered("u3", "todo verde", [])],
        created_at=now,
        updated_at=now,
        finished_at=None,
        tokens_spent=TokenUsage(10, 5),
    )


class FakeExecutionRepository(ExecutionRepository):
    """Repositorio de ejecuciones de prueba: solo lee y apunta el límite pedido."""

    def __init__(self, executions: list[Execution] | None = None) -> None:
        self.executions = list(executions or [])
        self.requested_limits: list[int] = []
        self.writes: list[str] = []

    async def find_recent(self, limit: int) -> list[Execution]:
        """Registra el límite pedido y devuelve las ejecuciones hasta ese tope."""
        self.requested_limits.append(limit)
        return list(self.executions)[:limit]

    async def save(self, execution: Execution) -> None:
        """No se usa: la query no escribe."""
        self.writes.append("save")

    async def find_by_id(self, execution_id: str) -> Execution | None:
        """No se usa en esta query."""
        return None

    async def mark_running(self, execution_id: str, started_at: datetime) -> bool:
        """No se usa: la query no escribe."""
        self.writes.append("mark_running")
        return False

    async def record_outcome(self, execution_id: str, outcome, position: int) -> None:
        """No se usa: la query no escribe."""
        self.writes.append("record_outcome")

    async def record_usage(self, execution_id: str, tokens_spent: TokenUsage) -> None:
        """No se usa: la query no escribe."""
        self.writes.append("record_usage")

    async def finish(self, execution_id: str, status: str, finished_at: datetime) -> bool:
        """No se usa: la query no escribe."""
        self.writes.append("finish")
        return False


class TestListExecutions:
    async def test_returns_one_dto_per_execution_with_its_units(self) -> None:
        """Devuelve un DTO por ejecución con su plan, sus resultados, su gasto y su coste."""
        fake = FakeExecutionRepository([_delivered_execution(), _running_execution()])
        query = ListExecutions(execution_repository=fake, price_per_million_tokens=1.0)

        result = await query.execute()

        assert [dto.execution_id for dto in result] == ["e1", "e2"]
        assert result[0].unit_ids == ["u1", "u2"]
        assert [outcome.unit_id for outcome in result[0].outcomes] == ["u1", "u2"]
        assert [outcome.unit_id for outcome in result[1].outcomes] == ["u3"]
        assert result[0].tokens.total == 1950
        assert result[0].estimated_cost is not None
        assert result[0].outcomes[0].tokens.total == 1500
        assert result[0].outcomes[1].tokens.total == 450
        assert result[0].outcomes[1].estimated_cost is not None

    async def test_without_a_price_the_cost_is_none(self) -> None:
        """Sin precio configurado el coste de la ejecución y de sus unidades es None."""
        fake = FakeExecutionRepository([_delivered_execution()])
        query = ListExecutions(execution_repository=fake)

        result = await query.execute()

        assert result[0].tokens.total == 1950
        assert result[0].estimated_cost is None
        assert result[0].outcomes[0].estimated_cost is None

    async def test_the_default_limit_is_twenty(self) -> None:
        """Sin límite, la query pide las veinte más recientes."""
        fake = FakeExecutionRepository([_delivered_execution()])

        await ListExecutions(execution_repository=fake).execute()

        assert fake.requested_limits == [DEFAULT_LIMIT]

    async def test_the_limit_is_bounded_to_the_listing_range(self) -> None:
        """El límite se acota al rango [MIN_LIMIT, MAX_LIMIT] antes de tocar el repositorio."""
        cases = [(7, 7), (0, MIN_LIMIT), (-3, MIN_LIMIT), (250, MAX_LIMIT)]
        for given, expected in cases:
            fake = FakeExecutionRepository([_delivered_execution()])

            await ListExecutions(execution_repository=fake).execute(given)

            assert fake.requested_limits == [expected]

    async def test_the_query_only_reads(self) -> None:
        """La query no llama a ningún método de escritura del repositorio."""
        fake = FakeExecutionRepository([_delivered_execution(), _running_execution()])

        await ListExecutions(execution_repository=fake).execute(5)

        assert fake.writes == []
