"""Tests de la raíz del agregado de una ejecución."""
from datetime import datetime, timezone

import pytest

from coetus.execution.domain.entities.execution import Execution
from coetus.execution.domain.entities.unit_outcome import UnitOutcome
from coetus.execution.domain.exceptions.contract import DuplicateUnitError
from coetus.execution.domain.exceptions.execution import (
    DuplicateUnitOutcomeError,
    ExecutionAlreadyStartedError,
    UnknownUnitError,
)
from coetus.execution.domain.value_objects.execution_status import (
    COMPLETED_EXECUTION_STATUS,
    ESCALATED_EXECUTION_STATUS,
    FAILED_EXECUTION_STATUS,
    PENDING_EXECUTION_STATUS,
    RUNNING_EXECUTION_STATUS,
    ExecutionStatus,
)
from coetus.execution.domain.value_objects.workspace_path import WorkspacePath
from coetus.shared.domain.exceptions import ValidationError
from coetus.shared.domain.token_usage import TokenUsage


def _execution(
    unit_ids: list[str] | None = None,
    status: str = PENDING_EXECUTION_STATUS,
    contract_id: str = "c1",
) -> Execution:
    """Construye una ejecución de dos unidades en el estado indicado."""
    now = datetime.now(timezone.utc)
    return Execution(
        id="e1",
        contract_id=contract_id,
        workspace=WorkspacePath("demo"),
        status=ExecutionStatus(status),
        unit_ids=list(unit_ids if unit_ids is not None else ["u1", "u2"]),
        outcomes=[],
        created_at=now,
        updated_at=now,
        finished_at=None,
    )


class TestExecutionValidation:
    def test_rejects_an_execution_without_contract(self) -> None:
        """Una ejecución sin contrato no se admite."""
        with pytest.raises(ValidationError):
            _execution(contract_id="")

    def test_rejects_an_execution_without_a_plan(self) -> None:
        """Una ejecución sin unidades no se admite."""
        with pytest.raises(ValidationError):
            _execution(unit_ids=[])

    def test_rejects_a_repeated_unit_in_the_plan(self) -> None:
        """El plan no puede repetir una unidad."""
        with pytest.raises(DuplicateUnitError):
            _execution(unit_ids=["u1", "u1"])


class TestExecutionStart:
    def test_start_leaves_the_execution_running(self) -> None:
        """Arrancar deja la ejecución en curso."""
        execution = _execution()

        execution.start()

        assert execution.status.value == RUNNING_EXECUTION_STATUS

    def test_starting_twice_is_rejected(self) -> None:
        """Arrancar dos veces lanza ExecutionAlreadyStartedError."""
        execution = _execution()
        execution.start()

        with pytest.raises(ExecutionAlreadyStartedError):
            execution.start()


class TestExecutionOutcomes:
    def test_records_one_outcome_per_unit(self) -> None:
        """Se registra un resultado por unidad y se puede consultar."""
        execution = _execution()
        execution.start()

        execution.record_outcome(UnitOutcome.delivered("u1"))
        execution.record_outcome(UnitOutcome.failed("u2", "el criterio falló"))

        assert execution.outcome_for("u1").status.value == "entregada"
        assert execution.outcome_for("u2").reason == "el criterio falló"
        assert execution.outcome_for("u3") is None
        assert execution.failed_unit_ids() == {"u2"}

    def test_a_second_outcome_for_the_same_unit_is_rejected(self) -> None:
        """Un segundo resultado para la misma unidad se rechaza."""
        execution = _execution()
        execution.start()
        execution.record_outcome(UnitOutcome.delivered("u1"))

        with pytest.raises(DuplicateUnitOutcomeError):
            execution.record_outcome(UnitOutcome.failed("u1", "otra vez"))

    def test_an_outcome_for_a_unit_outside_the_plan_is_rejected(self) -> None:
        """Una unidad que no está en el plan se rechaza."""
        execution = _execution()
        execution.start()

        with pytest.raises(UnknownUnitError):
            execution.record_outcome(UnitOutcome.delivered("u9"))

    def test_recording_before_start_is_rejected(self) -> None:
        """No se registra nada mientras la ejecución está pendiente."""
        execution = _execution()

        with pytest.raises(ExecutionAlreadyStartedError):
            execution.record_outcome(UnitOutcome.delivered("u1"))


class TestExecutionUsage:
    def test_an_execution_starts_with_no_spending(self) -> None:
        """Una ejecución arranca con gasto cero."""
        execution = _execution()

        assert execution.tokens_spent == TokenUsage.zero()
        assert execution.tokens_spent.total == 0

    def test_recording_usage_accumulates_the_spending(self) -> None:
        """`record_usage` acumula el uso de cada intento."""
        execution = _execution()
        execution.start()

        execution.record_usage(TokenUsage(input_tokens=100, output_tokens=50))
        execution.record_usage(TokenUsage(input_tokens=200, output_tokens=100))

        assert execution.tokens_spent == TokenUsage(300, 150)
        assert execution.tokens_spent.total == 450

    def test_recording_usage_before_starting_is_rejected(self) -> None:
        """El gasto se acumula en curso, nunca antes de arrancar."""
        execution = _execution()

        with pytest.raises(ExecutionAlreadyStartedError):
            execution.record_usage(TokenUsage(100, 50))

        assert execution.tokens_spent == TokenUsage.zero()

    def test_recording_usage_after_finishing_is_rejected(self) -> None:
        """El gasto tampoco se acumula después de cerrar la ejecución."""
        execution = _execution()
        execution.start()
        execution.finish()

        with pytest.raises(ExecutionAlreadyStartedError):
            execution.record_usage(TokenUsage(100, 50))

    def test_recording_usage_refreshes_the_timestamp(self) -> None:
        """Acumular gasto sella la marca de actualización."""
        execution = _execution()
        execution.start()
        before = execution.updated_at

        execution.record_usage(TokenUsage(100, 50))

        assert execution.updated_at >= before
        assert execution.updated_at.tzinfo is not None


class TestExecutionFinish:
    def test_finishes_completed_when_the_whole_plan_is_delivered(self) -> None:
        """Con todo el plan entregado la ejecución queda completada."""
        execution = _execution()
        execution.start()
        execution.record_outcome(UnitOutcome.delivered("u1"))
        execution.record_outcome(UnitOutcome.delivered("u2"))

        status = execution.finish()

        assert status.value == COMPLETED_EXECUTION_STATUS
        assert execution.status.value == COMPLETED_EXECUTION_STATUS
        assert execution.finished_at is not None
        assert execution.finished_at.tzinfo is not None

    def test_finishes_failed_when_a_unit_failed(self) -> None:
        """Con una unidad fallida la ejecución queda fallida."""
        execution = _execution()
        execution.start()
        execution.record_outcome(UnitOutcome.delivered("u1"))
        execution.record_outcome(UnitOutcome.failed("u2", "el criterio falló"))

        assert execution.finish().value == FAILED_EXECUTION_STATUS

    def test_finishes_failed_when_a_unit_has_no_outcome(self) -> None:
        """Una unidad que nadie procesó deja la ejecución fallida, no completada."""
        execution = _execution()
        execution.start()
        execution.record_outcome(UnitOutcome.delivered("u1"))

        assert execution.finish().value == FAILED_EXECUTION_STATUS

    def test_finishing_a_pending_execution_is_rejected(self) -> None:
        """Cerrar una ejecución que no está en curso se rechaza."""
        with pytest.raises(ExecutionAlreadyStartedError):
            _execution().finish()


class TestExecutionEscalation:
    def test_an_escalated_unit_closes_the_execution_as_escalated(self) -> None:
        """Con una unidad escalada la ejecución cierra escalada."""
        execution = _execution()
        execution.start()
        execution.record_outcome(UnitOutcome.delivered("u1"))
        execution.record_outcome(UnitOutcome.escalated("u2", "la unidad agotó sus reintentos"))

        status = execution.finish()

        assert status.value == ESCALATED_EXECUTION_STATUS
        assert execution.status.value == ESCALATED_EXECUTION_STATUS

    def test_the_escalation_wins_over_failed(self) -> None:
        """La escalada manda sobre fallida, aunque haya unidades sin resultado."""
        execution = _execution(unit_ids=["u1", "u2", "u3"])
        execution.start()
        execution.record_outcome(UnitOutcome.escalated("u1", "la interfaz declarada está rota"))

        assert execution.finish().value == ESCALATED_EXECUTION_STATUS

    def test_the_escalation_wins_over_completed(self) -> None:
        """La escalada manda sobre completada, aunque todo lo demás esté entregado."""
        execution = _execution()
        execution.start()
        execution.record_outcome(UnitOutcome.delivered("u1"))
        execution.record_outcome(UnitOutcome.escalated("u2", "nadie cubre el nivel requerido"))

        assert execution.finish().value == ESCALATED_EXECUTION_STATUS

    def test_escalated_unit_ids_returns_only_the_escalated_units(self) -> None:
        """Solo las unidades escaladas aparecen en su lista."""
        execution = _execution(unit_ids=["u1", "u2", "u3"])
        execution.start()
        execution.record_outcome(UnitOutcome.delivered("u1"))
        execution.record_outcome(UnitOutcome.failed("u2", "el criterio de la unidad falló"))
        execution.record_outcome(UnitOutcome.escalated("u3", "la unidad agotó sus reintentos"))

        assert execution.escalated_unit_ids() == {"u3"}
        assert execution.failed_unit_ids() == {"u2"}

    def test_units_without_an_outcome_do_not_break_the_closure(self) -> None:
        """Las unidades que la ejecución no procesó no impiden cerrar."""
        execution = _execution(unit_ids=["u1", "u2", "u3"])
        execution.start()
        execution.record_outcome(UnitOutcome.escalated("u1", "la unidad agotó sus reintentos"))

        assert execution.finish().value == ESCALATED_EXECUTION_STATUS
        assert execution.outcome_for("u2") is None
        assert execution.outcome_for("u3") is None
        assert execution.finished_at is not None
        assert execution.finished_at.tzinfo is not None
