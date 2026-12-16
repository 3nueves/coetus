"""Raíz del agregado Execution: el plan, su estado y sus resultados."""
from dataclasses import dataclass, field
from datetime import datetime, timezone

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
from coetus.execution.domain.value_objects.outcome_status import (
    DELIVERED_OUTCOME_STATUS,
    ESCALATED_OUTCOME_STATUS,
    FAILED_OUTCOME_STATUS,
)
from coetus.execution.domain.value_objects.workspace_path import WorkspacePath
from coetus.shared.domain.exceptions import ValidationError
from coetus.shared.domain.token_usage import TokenUsage


@dataclass
class Execution:
    """Ejecución de un contrato: su plan, su estado y sus resultados por unidad."""

    id: str
    contract_id: str
    workspace: WorkspacePath
    status: ExecutionStatus
    unit_ids: list[str]
    outcomes: list[UnitOutcome]
    created_at: datetime
    updated_at: datetime
    finished_at: datetime | None
    tokens_spent: TokenUsage = field(default_factory=TokenUsage.zero)

    def __post_init__(self) -> None:
        if not self.contract_id.strip():
            raise ValidationError("la ejecución necesita un contrato")
        if not self.unit_ids:
            raise ValidationError("la ejecución necesita al menos una unidad")
        seen: set[str] = set()
        for unit_id in self.unit_ids:
            if unit_id in seen:
                raise DuplicateUnitError(unit_id)
            seen.add(unit_id)

    def start(self) -> None:
        """Pasa la ejecución de pendiente a en curso."""
        if self.status.value != PENDING_EXECUTION_STATUS:
            raise ExecutionAlreadyStartedError(self.id)
        self.status = ExecutionStatus(RUNNING_EXECUTION_STATUS)
        self.updated_at = datetime.now(timezone.utc)

    def outcome_for(self, unit_id: str) -> UnitOutcome | None:
        """Devuelve el resultado de esa unidad, o None si no lo tiene."""
        for outcome in self.outcomes:
            if outcome.unit_id == unit_id:
                return outcome
        return None

    def record_outcome(self, outcome: UnitOutcome) -> None:
        """Registra el resultado de una unidad del plan: uno por unidad."""
        if self.status.value != RUNNING_EXECUTION_STATUS:
            raise ExecutionAlreadyStartedError(self.id)
        if outcome.unit_id not in self.unit_ids:
            raise UnknownUnitError(outcome.unit_id)
        if self.outcome_for(outcome.unit_id) is not None:
            raise DuplicateUnitOutcomeError(outcome.unit_id)
        self.outcomes.append(outcome)
        self.updated_at = datetime.now(timezone.utc)

    def record_usage(self, usage: TokenUsage) -> None:
        """Suma el uso de un intento al gasto acumulado de la ejecución."""
        if self.status.value != RUNNING_EXECUTION_STATUS:
            raise ExecutionAlreadyStartedError(self.id)
        self.tokens_spent = self.tokens_spent + usage
        self.updated_at = datetime.now(timezone.utc)

    def failed_unit_ids(self) -> set[str]:
        """Devuelve los identificadores de las unidades fallidas."""
        return {
            outcome.unit_id
            for outcome in self.outcomes
            if outcome.status.value == FAILED_OUTCOME_STATUS
        }

    def escalated_unit_ids(self) -> set[str]:
        """Devuelve los identificadores de las unidades escaladas al humano."""
        return {
            outcome.unit_id
            for outcome in self.outcomes
            if outcome.status.value == ESCALATED_OUTCOME_STATUS
        }

    def finish(self) -> ExecutionStatus:
        """Cierra la ejecución: escalada si alguna unidad escaló; si no, la regla de siempre."""
        if self.status.value != RUNNING_EXECUTION_STATUS:
            raise ExecutionAlreadyStartedError(self.id)
        if self.escalated_unit_ids():
            status = ESCALATED_EXECUTION_STATUS
        else:
            delivered = {
                outcome.unit_id
                for outcome in self.outcomes
                if outcome.status.value == DELIVERED_OUTCOME_STATUS
            }
            status = (
                COMPLETED_EXECUTION_STATUS
                if delivered == set(self.unit_ids)
                else FAILED_EXECUTION_STATUS
            )
        self.status = ExecutionStatus(status)
        now = datetime.now(timezone.utc)
        self.finished_at = now
        self.updated_at = now
        return self.status
