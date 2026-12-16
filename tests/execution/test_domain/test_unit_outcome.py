"""Tests del resultado por unidad de una ejecución."""
import dataclasses

import pytest

from coetus.execution.domain.entities.unit_outcome import (
    TOKEN_BUDGET_EXHAUSTED_REASON,
    UnitOutcome,
)
from coetus.execution.domain.exceptions.execution import (
    EmptyEscalationReasonError,
    EmptyFailureReasonError,
    EmptyOutcomeUnitError,
)
from coetus.execution.domain.value_objects.outcome_status import (
    DELIVERED_OUTCOME_STATUS,
    ESCALATED_OUTCOME_STATUS,
    FAILED_OUTCOME_STATUS,
    OutcomeStatus,
)
from coetus.execution.domain.value_objects.unit_attempt import (
    ORIGINAL_ATTEMPT,
    RETRY_WITH_CONTEXT,
    UnitAttempt,
)
from coetus.shared.domain.exceptions import ValidationError
from coetus.shared.domain.token_usage import TokenUsage


def _attempt(level: str, passed: bool, usage: TokenUsage | None = None) -> UnitAttempt:
    """Intento de una unidad con su nivel, su veredicto y su uso."""
    return UnitAttempt(
        level=level,
        agent_id="a1",
        passed=passed,
        reason=None if passed else "el criterio de la unidad falló",
        criterion_log="1 failed",
        usage=usage if usage is not None else TokenUsage.zero(),
    )


class TestUnitOutcome:
    def test_a_delivered_outcome_carries_no_reason(self) -> None:
        """La unidad entregada no lleva motivo y sí el log del criterio."""
        outcome = UnitOutcome.delivered("u1", "todo verde")

        assert outcome.unit_id == "u1"
        assert outcome.status.value == DELIVERED_OUTCOME_STATUS
        assert outcome.reason is None
        assert outcome.criterion_log == "todo verde"

    def test_a_failed_outcome_needs_a_reason(self) -> None:
        """Una unidad fallida con motivo vacío no se admite."""
        outcome = UnitOutcome.failed("u1", "el criterio falló", "log")

        assert outcome.status.value == FAILED_OUTCOME_STATUS
        assert outcome.reason == "el criterio falló"
        assert outcome.criterion_log == "log"

        for empty in ("", "   "):
            with pytest.raises(EmptyFailureReasonError):
                UnitOutcome.failed("u1", empty)

    def test_an_outcome_without_unit_is_rejected(self) -> None:
        """Un resultado sin unidad no se admite."""
        with pytest.raises(EmptyOutcomeUnitError):
            UnitOutcome.delivered("")

    def test_a_delivered_outcome_with_a_reason_is_rejected(self) -> None:
        """Una unidad entregada no puede llevar motivo."""
        with pytest.raises(ValidationError):
            UnitOutcome(
                unit_id="u1",
                status=UnitOutcome.delivered("u1").status,
                reason="no debería",
                criterion_log="",
            )

    def test_the_outcome_is_immutable(self) -> None:
        """El resultado se publica una vez y no se retoca."""
        outcome = UnitOutcome.delivered("u1")

        with pytest.raises(dataclasses.FrozenInstanceError):
            outcome.reason = "otro"


class TestUnitOutcomeEscalated:
    def test_an_escalated_outcome_needs_a_reason(self) -> None:
        """Una unidad escalada con motivo vacío no se admite."""
        outcome = UnitOutcome.escalated("u1", "la interfaz declarada está rota", "log")

        assert outcome.status.value == ESCALATED_OUTCOME_STATUS
        assert outcome.reason == "la interfaz declarada está rota"
        assert outcome.criterion_log == "log"

        for empty in ("", "   "):
            with pytest.raises(EmptyEscalationReasonError):
                UnitOutcome.escalated("u1", empty)

    def test_an_escalated_outcome_without_a_reason_is_rejected(self) -> None:
        """El motivo de la escalada no puede ser None."""
        with pytest.raises(EmptyEscalationReasonError):
            UnitOutcome.escalated("u1", None)  # type: ignore[arg-type]

    def test_a_delivered_outcome_still_carries_no_reason(self) -> None:
        """La entrega sigue sin admitir motivo."""
        assert UnitOutcome.delivered("u1").reason is None

        with pytest.raises(ValidationError):
            UnitOutcome(
                unit_id="u1",
                status=OutcomeStatus(DELIVERED_OUTCOME_STATUS),
                reason="motivo",
                criterion_log="",
            )


class TestUnitOutcomeAttempts:
    def test_a_delivered_outcome_keeps_its_attempts(self) -> None:
        """El resultado entregado conserva los intentos que lo consiguieron."""
        attempts = [_attempt(ORIGINAL_ATTEMPT, False), _attempt(RETRY_WITH_CONTEXT, True)]

        outcome = UnitOutcome.delivered("u1", "todo verde", attempts)

        assert outcome.attempts == attempts
        assert [attempt.level for attempt in outcome.attempts] == ["original", "n1"]
        assert [attempt.passed for attempt in outcome.attempts] == [False, True]

    def test_a_failed_outcome_keeps_its_attempts(self) -> None:
        """El resultado fallido conserva sus intentos."""
        attempts = [_attempt(ORIGINAL_ATTEMPT, False)]

        outcome = UnitOutcome.failed("u1", "el agente no completó la unidad", "", attempts)

        assert outcome.attempts == attempts

    def test_an_escalated_outcome_keeps_its_attempts(self) -> None:
        """El resultado escalado conserva sus intentos."""
        attempts = [_attempt(ORIGINAL_ATTEMPT, False), _attempt(RETRY_WITH_CONTEXT, False)]

        outcome = UnitOutcome.escalated("u1", "la unidad agotó sus reintentos", "", attempts)

        assert outcome.attempts == attempts
        assert len(outcome.attempts) == 2

    def test_an_outcome_without_attempts_carries_an_empty_list(self) -> None:
        """Las llamadas de la #5 (sin intentos) siguen siendo válidas."""
        assert UnitOutcome.delivered("u1").attempts == []
        assert UnitOutcome.failed("u1", "el criterio de la unidad falló").attempts == []
        assert UnitOutcome.escalated("u1", "motivo").attempts == []


class TestUnitOutcomeTokenSpending:
    def test_the_spending_of_a_unit_is_the_sum_of_its_attempts(self) -> None:
        """El gasto de una unidad es la suma del uso de todos sus intentos."""
        attempts = [
            _attempt(ORIGINAL_ATTEMPT, False, TokenUsage(100, 50)),
            _attempt(RETRY_WITH_CONTEXT, False, TokenUsage(200, 100)),
            _attempt(RETRY_WITH_CONTEXT, True, TokenUsage(300, 150)),
        ]

        outcome = UnitOutcome.delivered("u1", "todo verde", attempts)

        assert outcome.tokens_spent == TokenUsage(600, 300)
        assert outcome.tokens_spent.total == 900

    def test_the_spending_of_a_unit_without_attempts_is_zero(self) -> None:
        """Sin intentos el gasto de la unidad es cero."""
        assert UnitOutcome.delivered("u1").tokens_spent == TokenUsage.zero()
        assert UnitOutcome.escalated("u1", "motivo").tokens_spent == TokenUsage.zero()

    def test_the_spending_derives_from_the_attempts_and_is_not_a_field(self) -> None:
        """El gasto se deriva de los intentos: no hay ningún campo que se desincronice."""
        assert "tokens_spent" not in {
            field.name for field in dataclasses.fields(UnitOutcome)
        }

    def test_the_exhausted_budget_reason_builds_a_valid_escalation(self) -> None:
        """El motivo del presupuesto agotado es un motivo válido de escalada."""
        outcome = UnitOutcome.escalated(
            "u1",
            TOKEN_BUDGET_EXHAUSTED_REASON,
            "1 failed",
            [_attempt(ORIGINAL_ATTEMPT, False, TokenUsage(100, 50))],
        )

        assert outcome.status.value == ESCALATED_OUTCOME_STATUS
        assert outcome.reason == TOKEN_BUDGET_EXHAUSTED_REASON
        assert outcome.reason.strip()
        assert outcome.tokens_spent == TokenUsage(100, 50)

    def test_the_exhausted_budget_reason_still_needs_a_non_empty_text(self) -> None:
        """Una unidad escalada por presupuesto agotado sigue exigiendo un motivo no vacío."""
        with pytest.raises(EmptyEscalationReasonError):
            UnitOutcome.escalated("u1", "")
