"""Tests del repositorio SQLAlchemy de la ejecución contra SQLite in-memory."""
from datetime import datetime, timezone

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from coetus.execution.domain.entities.execution import Execution
from coetus.execution.domain.entities.unit_outcome import UnitOutcome
from coetus.execution.domain.value_objects.execution_status import (
    COMPLETED_EXECUTION_STATUS,
    PENDING_EXECUTION_STATUS,
    RUNNING_EXECUTION_STATUS,
    ExecutionStatus,
)
from coetus.execution.domain.value_objects.unit_attempt import (
    ORIGINAL_ATTEMPT,
    RECOMPOSE_UNIT,
    RETRY_WITH_CONTEXT,
    UnitAttempt,
)
from coetus.execution.domain.value_objects.workspace_path import WorkspacePath
from coetus.execution.infrastructure.persistence.models import ExecutionOutcomeModel
from coetus.execution.infrastructure.repositories.execution_repository import (
    SQLAlchemyExecutionRepository,
)
from coetus.shared.domain.token_usage import TokenUsage


def _attempt(
    level: str,
    passed: bool,
    agent_id: str = "a1",
    usage: TokenUsage | None = None,
) -> UnitAttempt:
    """Intento de una unidad con su nivel, su agente, su veredicto y su uso."""
    return UnitAttempt(
        level=level,
        agent_id=agent_id,
        passed=passed,
        reason=None if passed else "el criterio de la unidad falló",
        criterion_log="todo verde" if passed else "1 failed",
        usage=usage if usage is not None else TokenUsage.zero(),
    )


def _execution() -> Execution:
    """Construye la ejecución pendiente de un plan de dos unidades."""
    now = datetime.now(timezone.utc)
    return Execution(
        id="e1",
        contract_id="c1",
        workspace=WorkspacePath("demo"),
        status=ExecutionStatus(PENDING_EXECUTION_STATUS),
        unit_ids=["u1", "u2"],
        outcomes=[],
        created_at=now,
        updated_at=now,
        finished_at=None,
    )


class TestSQLAlchemyExecutionRepository:
    async def test_saves_and_reconstructs_the_aggregate(self, db_session: AsyncSession) -> None:
        """La ejecución guardada se recupera con su plan y sus resultados ordenados."""
        repository = SQLAlchemyExecutionRepository(db_session)
        execution = _execution()
        await repository.save(execution)
        execution.status = ExecutionStatus(RUNNING_EXECUTION_STATUS)
        await repository.record_outcome("e1", UnitOutcome.delivered("u1", "todo verde"), 0)
        await repository.record_outcome(
            "e1",
            UnitOutcome.failed("u2", "el criterio de la unidad falló", "1 failed"),
            1,
        )

        found = await repository.find_by_id("e1")

        assert found is not None
        assert found.contract_id == "c1"
        assert found.workspace.value == "demo"
        assert found.status.value == PENDING_EXECUTION_STATUS
        assert found.unit_ids == ["u1", "u2"]
        assert [outcome.unit_id for outcome in found.outcomes] == ["u1", "u2"]
        assert found.outcomes[0].reason is None
        assert found.outcomes[0].criterion_log == "todo verde"
        assert found.outcomes[1].status.value == "fallida"
        assert found.outcomes[1].reason == "el criterio de la unidad falló"
        assert found.finished_at is None

    async def test_orders_the_outcomes_by_position(self, db_session: AsyncSession) -> None:
        """Los resultados se devuelven en el orden en que se registraron."""
        repository = SQLAlchemyExecutionRepository(db_session)
        await repository.save(_execution())
        await repository.record_outcome("e1", UnitOutcome.delivered("u2"), 0)
        await repository.record_outcome("e1", UnitOutcome.delivered("u1"), 1)

        found = await repository.find_by_id("e1")

        assert [outcome.unit_id for outcome in found.outcomes] == ["u2", "u1"]

    async def test_returns_none_for_an_unknown_execution(self, db_session: AsyncSession) -> None:
        """Una ejecución desconocida no devuelve nada."""
        repository = SQLAlchemyExecutionRepository(db_session)

        assert await repository.find_by_id("missing") is None

    async def test_mark_running_wins_only_once(self, db_session: AsyncSession) -> None:
        """Arrancar gana la primera vez y pierde la segunda sin cambiar la fila."""
        repository = SQLAlchemyExecutionRepository(db_session)
        await repository.save(_execution())
        now = datetime.now(timezone.utc)

        first = await repository.mark_running("e1", now)
        second = await repository.mark_running("e1", now)

        assert first is True
        assert second is False
        found = await repository.find_by_id("e1")
        assert found.status.value == RUNNING_EXECUTION_STATUS

    async def test_finish_only_closes_a_running_execution(self, db_session: AsyncSession) -> None:
        """Cerrar exige que la ejecución esté en curso."""
        repository = SQLAlchemyExecutionRepository(db_session)
        await repository.save(_execution())
        now = datetime.now(timezone.utc)

        refused = await repository.finish("e1", COMPLETED_EXECUTION_STATUS, now)
        assert refused is False

        await repository.mark_running("e1", now)
        accepted = await repository.finish("e1", COMPLETED_EXECUTION_STATUS, now)

        assert accepted is True
        found = await repository.find_by_id("e1")
        assert found.status.value == COMPLETED_EXECUTION_STATUS
        assert found.finished_at is not None

    async def test_rejects_a_second_outcome_for_the_same_unit(
        self,
        db_session: AsyncSession,
    ) -> None:
        """El UNIQUE (execution_id, unit_id) impide dos resultados para una unidad."""
        repository = SQLAlchemyExecutionRepository(db_session)
        await repository.save(_execution())
        await repository.record_outcome("e1", UnitOutcome.delivered("u1"), 0)
        db_session.add(
            ExecutionOutcomeModel(
                id="dup",
                execution_id="e1",
                unit_id="u1",
                status="entregada",
                reason=None,
                criterion_log="",
                position=1,
            )
        )

        with pytest.raises(IntegrityError):
            await db_session.flush()


class TestSQLAlchemyExecutionRepositoryAttempts:
    async def test_reconstructs_the_attempts_of_each_unit_in_order(
        self,
        db_session: AsyncSession,
    ) -> None:
        """Los intentos de cada resultado viajan con él y vuelven en su orden."""
        repository = SQLAlchemyExecutionRepository(db_session)
        await repository.save(_execution())
        attempts = [
            _attempt(ORIGINAL_ATTEMPT, False, "a-u1"),
            _attempt(RETRY_WITH_CONTEXT, False, "a-u1"),
            _attempt(RECOMPOSE_UNIT, True, "a-u9"),
        ]
        await repository.record_outcome(
            "e1",
            UnitOutcome.delivered("u1", "todo verde", attempts),
            0,
        )

        found = await repository.find_by_id("e1")

        stored = found.outcomes[0].attempts
        assert [attempt.level for attempt in stored] == ["original", "n1", "n3"]
        assert [attempt.agent_id for attempt in stored] == ["a-u1", "a-u1", "a-u9"]
        assert [attempt.passed for attempt in stored] == [False, False, True]
        assert [attempt.reason for attempt in stored] == [
            "el criterio de la unidad falló",
            "el criterio de la unidad falló",
            None,
        ]
        assert [attempt.criterion_log for attempt in stored] == [
            "1 failed",
            "1 failed",
            "todo verde",
        ]

    async def test_an_escalated_outcome_survives_the_round_trip(
        self,
        db_session: AsyncSession,
    ) -> None:
        """Una unidad escalada conserva su estado, su motivo y sus intentos."""
        repository = SQLAlchemyExecutionRepository(db_session)
        await repository.save(_execution())
        attempts = [
            _attempt(ORIGINAL_ATTEMPT, False),
            _attempt(RETRY_WITH_CONTEXT, False),
        ]
        await repository.record_outcome(
            "e1",
            UnitOutcome.escalated("u1", "la unidad agotó sus reintentos", "1 failed", attempts),
            0,
        )

        found = await repository.find_by_id("e1")

        outcome = found.outcomes[0]
        assert outcome.status.value == "escalada"
        assert outcome.reason == "la unidad agotó sus reintentos"
        assert len(outcome.attempts) == 2
        assert [attempt.level for attempt in outcome.attempts] == ["original", "n1"]

    async def test_an_outcome_without_attempts_is_stored_with_an_empty_list(
        self,
        db_session: AsyncSession,
    ) -> None:
        """Un resultado de la #5 (sin intentos) se guarda con lista vacía."""
        repository = SQLAlchemyExecutionRepository(db_session)
        await repository.save(_execution())
        await repository.record_outcome("e1", UnitOutcome.delivered("u1"), 0)

        found = await repository.find_by_id("e1")

        assert found.outcomes[0].attempts == []

    async def test_the_unique_still_rejects_a_second_outcome(
        self,
        db_session: AsyncSession,
    ) -> None:
        """El UNIQUE (execution_id, unit_id) sigue impidiendo dos resultados por unidad."""
        repository = SQLAlchemyExecutionRepository(db_session)
        await repository.save(_execution())
        await repository.record_outcome("e1", UnitOutcome.delivered("u1"), 0)
        db_session.add(
            ExecutionOutcomeModel(
                id="dup-attempts",
                execution_id="e1",
                unit_id="u1",
                status="entregada",
                reason=None,
                criterion_log="",
                attempts=[],
                position=1,
            )
        )

        with pytest.raises(IntegrityError):
            await db_session.flush()


class TestSQLAlchemyExecutionRepositoryUsage:
    async def test_the_accumulator_travels_back_and_forth(self, db_session: AsyncSession) -> None:
        """El gasto acumulado de la ejecución viaja de ida y vuelta con `save`."""
        repository = SQLAlchemyExecutionRepository(db_session)
        execution = _execution()
        execution.tokens_spent = TokenUsage(input_tokens=1200, output_tokens=300)
        await repository.save(execution)

        found = await repository.find_by_id("e1")

        assert found.tokens_spent == TokenUsage(1200, 300)
        assert found.tokens_spent.total == 1500

    async def test_an_execution_without_usage_starts_at_zero(self, db_session: AsyncSession) -> None:
        """Una ejecución que aún no ha gastado nada se lee con uso cero."""
        repository = SQLAlchemyExecutionRepository(db_session)
        await repository.save(_execution())

        found = await repository.find_by_id("e1")

        assert found.tokens_spent == TokenUsage.zero()

    async def test_record_usage_updates_the_accumulator(self, db_session: AsyncSession) -> None:
        """`record_usage` actualiza el acumulador persistido de la ejecución."""
        repository = SQLAlchemyExecutionRepository(db_session)
        await repository.save(_execution())

        await repository.record_usage("e1", TokenUsage(input_tokens=100, output_tokens=50))
        await repository.record_usage("e1", TokenUsage(input_tokens=300, output_tokens=150))

        found = await repository.find_by_id("e1")
        assert found.tokens_spent == TokenUsage(300, 150)

    async def test_the_usage_of_each_attempt_is_persisted_with_its_outcome(
        self,
        db_session: AsyncSession,
    ) -> None:
        """El uso de cada intento viaja con su unidad y se reconstruye con ella."""
        repository = SQLAlchemyExecutionRepository(db_session)
        await repository.save(_execution())
        attempts = [
            _attempt(ORIGINAL_ATTEMPT, False, "a-u1", TokenUsage(100, 50)),
            _attempt(RETRY_WITH_CONTEXT, False, "a-u1", TokenUsage(200, 100)),
            _attempt(RECOMPOSE_UNIT, True, "a-u9", TokenUsage(300, 150)),
        ]
        await repository.record_outcome(
            "e1",
            UnitOutcome.delivered("u1", "todo verde", attempts),
            0,
        )

        found = await repository.find_by_id("e1")

        stored = found.outcomes[0].attempts
        assert [attempt.usage for attempt in stored] == [
            TokenUsage(100, 50),
            TokenUsage(200, 100),
            TokenUsage(300, 150),
        ]
        assert found.outcomes[0].tokens_spent == TokenUsage(600, 300)

    async def test_an_attempt_without_the_usage_key_is_read_with_zero_usage(
        self,
        db_session: AsyncSession,
    ) -> None:
        """Un intento de las features #6–#9 (sin la clave `usage`) se lee con uso cero."""
        repository = SQLAlchemyExecutionRepository(db_session)
        await repository.save(_execution())
        db_session.add(
            ExecutionOutcomeModel(
                id="old-attempt",
                execution_id="e1",
                unit_id="u1",
                status="entregada",
                reason=None,
                criterion_log="todo verde",
                attempts=[
                    {
                        "level": ORIGINAL_ATTEMPT,
                        "agent_id": "a-u1",
                        "passed": True,
                        "reason": None,
                        "criterion_log": "todo verde",
                    }
                ],
                position=0,
            )
        )
        await db_session.flush()

        found = await repository.find_by_id("e1")

        assert found.outcomes[0].attempts[0].usage == TokenUsage.zero()
        assert found.outcomes[0].tokens_spent == TokenUsage.zero()

    async def test_the_accumulator_matches_the_sum_of_the_attempts(
        self,
        db_session: AsyncSession,
    ) -> None:
        """El acumulador persistido coincide con la suma del uso de los intentos."""
        repository = SQLAlchemyExecutionRepository(db_session)
        await repository.save(_execution())
        first = [_attempt(ORIGINAL_ATTEMPT, False, "a-u1", TokenUsage(100, 50))]
        second = [
            _attempt(ORIGINAL_ATTEMPT, False, "a-u2", TokenUsage(10, 5)),
            _attempt(RETRY_WITH_CONTEXT, True, "a-u2", TokenUsage(20, 10)),
        ]
        await repository.record_outcome(
            "e1",
            UnitOutcome.delivered("u1", "todo verde", first),
            0,
        )
        await repository.record_outcome(
            "e1",
            UnitOutcome.delivered("u2", "todo verde", second),
            1,
        )
        total = TokenUsage(130, 65)
        await repository.record_usage("e1", total)

        found = await repository.find_by_id("e1")

        summed = TokenUsage.zero()
        for outcome in found.outcomes:
            summed = summed + outcome.tokens_spent
        assert found.tokens_spent == summed == total


def _execution_at(execution_id: str, created_at: datetime) -> Execution:
    """Construye una ejecución pendiente con su identificador y su instante de creación."""
    return Execution(
        id=execution_id,
        contract_id="c1",
        workspace=WorkspacePath(f"demo-{execution_id}"),
        status=ExecutionStatus(PENDING_EXECUTION_STATUS),
        unit_ids=["u1", "u2"],
        outcomes=[],
        created_at=created_at,
        updated_at=created_at,
        finished_at=None,
    )


class TestSQLAlchemyExecutionRepositoryRecent:
    async def test_returns_the_newest_first(self, db_session: AsyncSession) -> None:
        """find_recent devuelve las ejecuciones de la más nueva a la más antigua."""
        repository = SQLAlchemyExecutionRepository(db_session)
        base = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
        await repository.save(_execution_at("e1", base))
        await repository.save(_execution_at("e2", base.replace(minute=1)))
        await repository.save(_execution_at("e3", base.replace(minute=2)))

        recent = await repository.find_recent(10)

        assert [execution.id for execution in recent] == ["e3", "e2", "e1"]

    async def test_respects_the_limit(self, db_session: AsyncSession) -> None:
        """find_recent no devuelve más filas que el límite pedido."""
        repository = SQLAlchemyExecutionRepository(db_session)
        base = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
        await repository.save(_execution_at("e1", base))
        await repository.save(_execution_at("e2", base.replace(minute=1)))
        await repository.save(_execution_at("e3", base.replace(minute=2)))

        recent = await repository.find_recent(2)

        assert [execution.id for execution in recent] == ["e3", "e2"]

    async def test_returns_an_empty_list_without_rows(self, db_session: AsyncSession) -> None:
        """Sin ejecuciones guardadas, find_recent devuelve la lista vacía."""
        repository = SQLAlchemyExecutionRepository(db_session)

        assert await repository.find_recent(5) == []

    async def test_reconstructs_the_whole_aggregate(self, db_session: AsyncSession) -> None:
        """Reconstruye estado, motivo, intentos con su nivel y su log, y el log de la unidad."""
        repository = SQLAlchemyExecutionRepository(db_session)
        await repository.save(_execution())
        await repository.mark_running("e1", datetime.now(timezone.utc))
        attempts = [
            _attempt(ORIGINAL_ATTEMPT, False, "a-u1"),
            _attempt(RETRY_WITH_CONTEXT, True, "a-u1"),
        ]
        await repository.record_outcome(
            "e1",
            UnitOutcome.delivered("u1", "todo verde", attempts),
            0,
        )
        await repository.record_outcome(
            "e1",
            UnitOutcome.failed("u2", "el criterio de la unidad falló", "1 failed"),
            1,
        )

        recent = await repository.find_recent(5)

        found = recent[0]
        assert found.status.value == RUNNING_EXECUTION_STATUS
        assert [outcome.unit_id for outcome in found.outcomes] == ["u1", "u2"]
        first = found.outcomes[0]
        assert first.status.value == "entregada"
        assert first.criterion_log == "todo verde"
        assert [attempt.level for attempt in first.attempts] == ["original", "n1"]
        assert [attempt.criterion_log for attempt in first.attempts] == ["1 failed", "todo verde"]
        second = found.outcomes[1]
        assert second.status.value == "fallida"
        assert second.reason == "el criterio de la unidad falló"
        assert second.criterion_log == "1 failed"
