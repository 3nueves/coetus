"""Entidad UnitOutcome: el resultado de ejecutar una unidad del plan."""
from dataclasses import dataclass, field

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
from coetus.execution.domain.value_objects.unit_attempt import UnitAttempt
from coetus.shared.domain.exceptions import ValidationError
from coetus.shared.domain.token_usage import TokenUsage

CRITERION_FAILED_REASON = "el criterio de la unidad falló"
DEPENDENCY_BLOCKED_REASON = "la dependencia no se entregó"
ARTIFACT_UNAVAILABLE_REASON = "el artefacto ya no estaba libre"
AGENT_FAILED_REASON = "el agente no completó la unidad"
CRITERION_TIMEOUT_LOG = "el criterio agotó el tiempo límite"
INTERFACE_BROKEN_REASON = "la interfaz declarada está rota"
BUDGET_EXHAUSTED_REASON = "la unidad agotó sus reintentos"
GLOBAL_BUDGET_EXHAUSTED_REASON = "la ejecución agotó su techo de reintentos"
UNCOVERED_LEVEL_REASON = "nadie cubre el nivel requerido de la unidad"
REPAIR_UNAVAILABLE_REASON = "no se pudo calcular el siguiente candidato"
TOKEN_BUDGET_EXHAUSTED_REASON = "la ejecucion agoto su techo de tokens"


@dataclass(frozen=True)
class UnitOutcome:
    """Resultado de una unidad: entregada, fallida o escalada, con sus intentos."""

    unit_id: str
    status: OutcomeStatus
    reason: str | None
    criterion_log: str
    attempts: list[UnitAttempt] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.unit_id.strip():
            raise EmptyOutcomeUnitError(self.unit_id)
        if self.status.value == FAILED_OUTCOME_STATUS and not (self.reason or "").strip():
            raise EmptyFailureReasonError(self.unit_id)
        if self.status.value == ESCALATED_OUTCOME_STATUS and not (self.reason or "").strip():
            raise EmptyEscalationReasonError(self.unit_id)
        if self.status.value == DELIVERED_OUTCOME_STATUS and self.reason is not None:
            raise ValidationError(f"la unidad entregada {self.unit_id} no lleva motivo")

    @property
    def tokens_spent(self) -> TokenUsage:
        """Gasto de la unidad: la suma del uso de todos sus intentos."""
        total = TokenUsage.zero()
        for attempt in self.attempts:
            total = total + attempt.usage
        return total

    @classmethod
    def delivered(
        cls,
        unit_id: str,
        criterion_log: str = "",
        attempts: list[UnitAttempt] | None = None,
    ) -> "UnitOutcome":
        """Crea el resultado de una unidad entregada."""
        return cls(
            unit_id=unit_id,
            status=OutcomeStatus(DELIVERED_OUTCOME_STATUS),
            reason=None,
            criterion_log=criterion_log,
            attempts=list(attempts or []),
        )

    @classmethod
    def failed(
        cls,
        unit_id: str,
        reason: str,
        criterion_log: str = "",
        attempts: list[UnitAttempt] | None = None,
    ) -> "UnitOutcome":
        """Crea el resultado de una unidad fallida con su motivo."""
        return cls(
            unit_id=unit_id,
            status=OutcomeStatus(FAILED_OUTCOME_STATUS),
            reason=reason,
            criterion_log=criterion_log,
            attempts=list(attempts or []),
        )

    @classmethod
    def escalated(
        cls,
        unit_id: str,
        reason: str,
        criterion_log: str = "",
        attempts: list[UnitAttempt] | None = None,
    ) -> "UnitOutcome":
        """Crea el resultado de una unidad escalada al humano con su motivo."""
        return cls(
            unit_id=unit_id,
            status=OutcomeStatus(ESCALATED_OUTCOME_STATUS),
            reason=reason,
            criterion_log=criterion_log,
            attempts=list(attempts or []),
        )
