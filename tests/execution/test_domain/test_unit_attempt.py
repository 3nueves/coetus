"""Tests del intento de una unidad: sus niveles, su motivo y su inmutabilidad."""
import dataclasses

import pytest

from coetus.execution.domain.value_objects.unit_attempt import (
    CHANGE_AGENT,
    ORIGINAL_ATTEMPT,
    RECOMPOSE_UNIT,
    RETRY_WITH_CONTEXT,
    VALID_REPAIR_LEVELS,
    UnitAttempt,
)
from coetus.shared.domain.exceptions import ValidationError
from coetus.shared.domain.token_usage import TokenUsage


def _attempt(**overrides: object) -> UnitAttempt:
    """Construye un intento original que falla, con lo que se quiera cambiar."""
    arguments: dict[str, object] = {
        "level": ORIGINAL_ATTEMPT,
        "agent_id": "a1",
        "passed": False,
        "reason": "el criterio de la unidad falló",
        "criterion_log": "1 failed",
    }
    arguments.update(overrides)
    return UnitAttempt(**arguments)  # type: ignore[arg-type]


class TestUnitAttemptLevels:
    def test_accepts_the_four_repair_levels(self) -> None:
        """El original, N1, N2 y N3 son los cuatro niveles admitidos."""
        for level in (ORIGINAL_ATTEMPT, RETRY_WITH_CONTEXT, CHANGE_AGENT, RECOMPOSE_UNIT):
            assert _attempt(level=level).level == level

        assert VALID_REPAIR_LEVELS == {"original", "n1", "n2", "n3"}

    def test_rejects_a_level_outside_the_catalogue(self) -> None:
        """Un nivel que no es del catálogo lanza ValidationError."""
        with pytest.raises(ValidationError):
            _attempt(level="n4")


class TestUnitAttemptValidation:
    def test_needs_an_agent(self) -> None:
        """Un intento sin agente no se admite."""
        for empty in ("", "   "):
            with pytest.raises(ValidationError):
                _attempt(agent_id=empty)

    def test_an_attempt_that_passed_carries_no_reason(self) -> None:
        """El intento que pasa no lleva motivo."""
        attempt = _attempt(passed=True, reason=None, criterion_log="todo verde")

        assert attempt.passed is True
        assert attempt.reason is None

        with pytest.raises(ValidationError):
            _attempt(passed=True, reason="no debería")

    def test_an_attempt_that_failed_needs_a_reason(self) -> None:
        """El intento que falla exige un motivo no vacío."""
        assert _attempt(reason="el criterio de la unidad falló").passed is False

        for empty in ("", "   ", None):
            with pytest.raises(ValidationError):
                _attempt(reason=empty)

    def test_keeps_the_log_of_the_criterion(self) -> None:
        """El intento guarda el log del criterio que lo juzgó."""
        assert _attempt(criterion_log="1 failed").criterion_log == "1 failed"

    def test_is_immutable(self) -> None:
        """Un intento se registra una vez y no se retoca."""
        attempt = _attempt()

        with pytest.raises(dataclasses.FrozenInstanceError):
            attempt.passed = True


class TestUnitAttemptUsage:
    def test_an_attempt_carries_the_usage_of_its_call(self) -> None:
        """El intento registra el uso de su propia llamada al modelo."""
        attempt = _attempt(usage=TokenUsage(input_tokens=1200, output_tokens=300))

        assert attempt.usage == TokenUsage(input_tokens=1200, output_tokens=300)
        assert attempt.usage.total == 1500

    def test_the_usage_defaults_to_zero(self) -> None:
        """Sin uso declarado (un fallo del agente) el intento arranca en cero."""
        assert _attempt().usage == TokenUsage.zero()

    def test_the_invariants_of_the_repair_are_unchanged(self) -> None:
        """Los invariantes de la #6 (niveles, agente y motivo) siguen igual."""
        with pytest.raises(ValidationError):
            _attempt(level="n4")
        with pytest.raises(ValidationError):
            _attempt(agent_id="   ")
        with pytest.raises(ValidationError):
            _attempt(passed=True, reason="no debería")

        assert _attempt(usage=TokenUsage(1, 2)).passed is False
