"""Tests de la query que lee una ejecución con el resultado de cada unidad."""
import inspect
from datetime import datetime, timezone

import pytest

from coetus.execution.application.queries.get_execution import GetExecution
from coetus.execution.domain.entities.execution import Execution
from coetus.execution.domain.entities.unit_outcome import UnitOutcome
from coetus.execution.domain.exceptions.execution import ExecutionNotFoundError
from coetus.execution.domain.value_objects.execution_status import (
    COMPLETED_EXECUTION_STATUS,
    ExecutionStatus,
)
from coetus.execution.domain.value_objects.outcome_status import FAILED_OUTCOME_STATUS
from coetus.execution.domain.value_objects.unit_attempt import (
    ORIGINAL_ATTEMPT,
    RETRY_WITH_CONTEXT,
    UnitAttempt,
)
from coetus.execution.domain.value_objects.workspace_path import WorkspacePath
from coetus.shared.domain.token_usage import TokenUsage


class FakeExecutionRepository:
    """Repositorio de ejecuciones de prueba: solo sabe leer."""

    def __init__(self, execution: Execution | None = None) -> None:
        self.execution = execution

    async def find_by_id(self, execution_id: str) -> Execution | None:
        """Devuelve la ejecución prefijada si coincide el identificador."""
        if self.execution is None or self.execution.id != execution_id:
            return None
        return self.execution


def _attempt(level: str, passed: bool, usage: TokenUsage) -> UnitAttempt:
    """Intento de una unidad con su nivel, su veredicto y su uso."""
    return UnitAttempt(
        level=level,
        agent_id="a-u1",
        passed=passed,
        reason=None if passed else "el criterio de la unidad falló",
        criterion_log="todo verde" if passed else "1 failed",
        usage=usage,
    )


def _execution() -> Execution:
    """Ejecución cerrada con una unidad entregada y otra fallida."""
    now = datetime.now(timezone.utc)
    return Execution(
        id="e1",
        contract_id="c1",
        workspace=WorkspacePath("demo"),
        status=ExecutionStatus(COMPLETED_EXECUTION_STATUS),
        unit_ids=["u1", "u2"],
        outcomes=[
            UnitOutcome.delivered("u1", "todo verde"),
            UnitOutcome.failed("u2", "el criterio de la unidad falló", "1 failed"),
        ],
        created_at=now,
        updated_at=now,
        finished_at=now,
    )


def _execution_with_usage() -> Execution:
    """Ejecución que acumuló gasto, con los usos de sus intentos."""
    execution = _execution()
    execution.outcomes = [
        UnitOutcome.delivered(
            "u1",
            "todo verde",
            [_attempt(ORIGINAL_ATTEMPT, True, TokenUsage(1200, 300))],
        ),
        UnitOutcome.failed(
            "u2",
            "el criterio de la unidad falló",
            "1 failed",
            [
                _attempt(ORIGINAL_ATTEMPT, False, TokenUsage(100, 50)),
                _attempt(RETRY_WITH_CONTEXT, False, TokenUsage(200, 100)),
            ],
        ),
    ]
    execution.tokens_spent = TokenUsage(1500, 450)
    return execution


class TestGetExecution:
    async def test_returns_the_status_the_plan_and_every_outcome(self) -> None:
        """La ejecución se devuelve con su plan y el resultado de cada unidad."""
        execution = _execution()
        use_case = GetExecution(execution_repository=FakeExecutionRepository(execution))

        result = await use_case.execute("e1")

        assert result.execution_id == "e1"
        assert result.contract_id == "c1"
        assert result.workspace == "demo"
        assert result.status == COMPLETED_EXECUTION_STATUS
        assert result.unit_ids == ["u1", "u2"]
        assert [outcome.unit_id for outcome in result.outcomes] == ["u1", "u2"]
        assert result.outcomes[0].status == "entregada"
        assert result.outcomes[0].reason is None
        assert result.outcomes[0].criterion_log == "todo verde"
        assert result.outcomes[1].status == FAILED_OUTCOME_STATUS
        assert result.outcomes[1].reason == "el criterio de la unidad falló"
        assert result.outcomes[1].criterion_log == "1 failed"
        assert result.finished_at == execution.finished_at

    async def test_an_unknown_execution_raises(self) -> None:
        """Una ejecución que no existe lanza ExecutionNotFoundError."""
        use_case = GetExecution(execution_repository=FakeExecutionRepository())

        with pytest.raises(ExecutionNotFoundError):
            await use_case.execute("missing")

    def test_is_read_only(self) -> None:
        """La query no publica eventos: solo recibe el repositorio y el precio."""
        parameters = set(inspect.signature(GetExecution.__init__).parameters)

        assert parameters == {
            "self",
            "execution_repository",
            "price_per_million_tokens",
        }


class TestGetExecutionBudget:
    async def test_reports_the_tokens_and_the_estimated_cost_with_a_price(self) -> None:
        """Con precio, la ejecución informa de sus tokens y de su coste estimado."""
        use_case = GetExecution(
            execution_repository=FakeExecutionRepository(_execution_with_usage()),
            price_per_million_tokens=0.3,
        )

        result = await use_case.execute("e1")

        assert result.tokens.total == 1950
        assert result.tokens.input_tokens == 1500
        assert result.tokens.output_tokens == 450
        assert result.estimated_cost == 0.000585

    async def test_reports_the_tokens_and_the_cost_of_each_unit_and_attempt(self) -> None:
        """Cada unidad informa de su gasto y de su coste, y cada intento de su uso."""
        use_case = GetExecution(
            execution_repository=FakeExecutionRepository(_execution_with_usage()),
            price_per_million_tokens=0.3,
        )

        result = await use_case.execute("e1")

        first, second = result.outcomes
        assert first.tokens.total == 1500
        assert first.estimated_cost == 0.00045
        assert [attempt.usage.total for attempt in first.attempts] == [1500]
        assert second.tokens.total == 450
        assert second.estimated_cost == 0.000135
        assert [attempt.usage.total for attempt in second.attempts] == [150, 300]

    async def test_without_a_price_the_cost_is_null_and_the_tokens_are_still_reported(self) -> None:
        """Sin precio, `estimated_cost` es None en los dos niveles y los tokens siguen viajando."""
        use_case = GetExecution(
            execution_repository=FakeExecutionRepository(_execution_with_usage()),
        )

        result = await use_case.execute("e1")

        assert result.tokens.total == 1950
        assert result.estimated_cost is None
        assert [outcome.estimated_cost for outcome in result.outcomes] == [None, None]
        assert [outcome.tokens.total for outcome in result.outcomes] == [1500, 450]
