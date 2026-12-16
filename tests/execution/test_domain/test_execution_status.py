"""Tests de los estados de la ejecución y de sus resultados."""
import pytest

from coetus.execution.domain.value_objects.execution_status import (
    COMPLETED_EXECUTION_STATUS,
    ESCALATED_EXECUTION_STATUS,
    FAILED_EXECUTION_STATUS,
    PENDING_EXECUTION_STATUS,
    RUNNING_EXECUTION_STATUS,
    VALID_EXECUTION_STATUSES,
    ExecutionStatus,
)
from coetus.execution.domain.value_objects.outcome_status import (
    DELIVERED_OUTCOME_STATUS,
    ESCALATED_OUTCOME_STATUS,
    FAILED_OUTCOME_STATUS,
    VALID_OUTCOME_STATUSES,
    OutcomeStatus,
)
from coetus.shared.domain.exceptions import ValidationError


class TestExecutionStatus:
    def test_accepts_the_five_statuses_of_the_execution(self) -> None:
        """Pendiente, en curso, completada, fallida y escalada se aceptan."""
        for value in (
            PENDING_EXECUTION_STATUS,
            RUNNING_EXECUTION_STATUS,
            COMPLETED_EXECUTION_STATUS,
            FAILED_EXECUTION_STATUS,
            ESCALATED_EXECUTION_STATUS,
        ):
            assert ExecutionStatus(value).value == value

        assert VALID_EXECUTION_STATUSES == {
            "pendiente",
            "en_curso",
            "completada",
            "fallida",
            "escalada",
        }

    def test_rejects_a_status_outside_the_catalogue(self) -> None:
        """Un estado fuera del catálogo lanza ValidationError."""
        with pytest.raises(ValidationError):
            ExecutionStatus("volando")

    def test_is_frozen(self) -> None:
        """El estado es inmutable."""
        with pytest.raises(AttributeError):
            ExecutionStatus(PENDING_EXECUTION_STATUS).value = RUNNING_EXECUTION_STATUS


class TestOutcomeStatus:
    def test_accepts_the_three_statuses_of_the_outcome(self) -> None:
        """Entregada, fallida y escalada se aceptan."""
        assert OutcomeStatus(DELIVERED_OUTCOME_STATUS).value == "entregada"
        assert OutcomeStatus(FAILED_OUTCOME_STATUS).value == "fallida"
        assert OutcomeStatus(ESCALATED_OUTCOME_STATUS).value == "escalada"
        assert VALID_OUTCOME_STATUSES == {"entregada", "fallida", "escalada"}

    def test_rejects_a_status_outside_the_catalogue(self) -> None:
        """Un estado fuera del catálogo lanza ValidationError."""
        with pytest.raises(ValidationError):
            OutcomeStatus("a medias")

    def test_escalated_is_a_status_of_both_the_execution_and_the_outcome(self) -> None:
        """La escalada es un estado propio de la ejecución y del resultado."""
        assert ESCALATED_EXECUTION_STATUS == ESCALATED_OUTCOME_STATUS == "escalada"
        assert ESCALATED_EXECUTION_STATUS in VALID_EXECUTION_STATUSES
        assert ESCALATED_OUTCOME_STATUS in VALID_OUTCOME_STATUSES
