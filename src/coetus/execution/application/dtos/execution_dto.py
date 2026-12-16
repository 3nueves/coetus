"""DTOs de salida de una ejecución y de sus resultados por unidad."""
from dataclasses import dataclass, field
from datetime import datetime

from coetus.execution.domain.entities.execution import Execution
from coetus.execution.domain.entities.unit_outcome import UnitOutcome
from coetus.execution.domain.services.token_budget import estimated_cost
from coetus.execution.domain.value_objects.unit_attempt import UnitAttempt
from coetus.shared.domain.token_usage import TokenUsage


@dataclass(frozen=True)
class TokenUsageDTO:
    """Vista del uso de tokens: entrada, salida y total."""

    input_tokens: int
    output_tokens: int

    @property
    def total(self) -> int:
        """Tokens totales del uso."""
        return self.input_tokens + self.output_tokens

    @classmethod
    def from_entity(cls, usage: TokenUsage) -> "TokenUsageDTO":
        """Convierte el uso de dominio en DTO."""
        return cls(input_tokens=usage.input_tokens, output_tokens=usage.output_tokens)


def _zero_usage_dto() -> TokenUsageDTO:
    """Uso nulo por defecto de los campos nuevos."""
    return TokenUsageDTO.from_entity(TokenUsage.zero())


@dataclass(frozen=True)
class UnitAttemptDTO:
    """Vista de un intento de ejecutar una unidad."""

    level: str
    agent_id: str
    passed: bool
    reason: str | None
    criterion_log: str
    usage: TokenUsageDTO = field(default_factory=_zero_usage_dto)

    @classmethod
    def from_entity(cls, attempt: UnitAttempt) -> "UnitAttemptDTO":
        """Convierte el intento de dominio en DTO."""
        return cls(
            level=attempt.level,
            agent_id=attempt.agent_id,
            passed=attempt.passed,
            reason=attempt.reason,
            criterion_log=attempt.criterion_log,
            usage=TokenUsageDTO.from_entity(attempt.usage),
        )


@dataclass(frozen=True)
class UnitOutcomeDTO:
    """Vista del resultado de una unidad del plan, con sus intentos."""

    unit_id: str
    status: str
    reason: str | None
    criterion_log: str
    attempts: list[UnitAttemptDTO] = field(default_factory=list)
    tokens: TokenUsageDTO = field(default_factory=_zero_usage_dto)
    estimated_cost: float | None = None

    @classmethod
    def from_entity(
        cls,
        outcome: UnitOutcome,
        price_per_million_tokens: float = 0.0,
    ) -> "UnitOutcomeDTO":
        """Convierte el resultado de dominio en DTO, con su gasto y su coste."""
        return cls(
            unit_id=outcome.unit_id,
            status=outcome.status.value,
            reason=outcome.reason,
            criterion_log=outcome.criterion_log,
            attempts=[UnitAttemptDTO.from_entity(attempt) for attempt in outcome.attempts],
            tokens=TokenUsageDTO.from_entity(outcome.tokens_spent),
            estimated_cost=estimated_cost(outcome.tokens_spent, price_per_million_tokens),
        )


@dataclass(frozen=True)
class ExecutionDTO:
    """Vista completa de una ejecución: su plan y el resultado de cada unidad."""

    execution_id: str
    contract_id: str
    workspace: str
    status: str
    unit_ids: list[str]
    outcomes: list[UnitOutcomeDTO]
    created_at: datetime
    finished_at: datetime | None
    tokens: TokenUsageDTO = field(default_factory=_zero_usage_dto)
    estimated_cost: float | None = None

    @classmethod
    def from_entity(
        cls,
        execution: Execution,
        price_per_million_tokens: float = 0.0,
    ) -> "ExecutionDTO":
        """Convierte el agregado de dominio en DTO, con su gasto y su coste."""
        return cls(
            execution_id=execution.id,
            contract_id=execution.contract_id,
            workspace=execution.workspace.value,
            status=execution.status.value,
            unit_ids=list(execution.unit_ids),
            outcomes=[
                UnitOutcomeDTO.from_entity(outcome, price_per_million_tokens)
                for outcome in execution.outcomes
            ],
            created_at=execution.created_at,
            finished_at=execution.finished_at,
            tokens=TokenUsageDTO.from_entity(execution.tokens_spent),
            estimated_cost=estimated_cost(execution.tokens_spent, price_per_million_tokens),
        )
