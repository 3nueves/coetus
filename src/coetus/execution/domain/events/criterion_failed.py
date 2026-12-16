"""Evento de dominio emitido cuando el criterio de una unidad falla."""
from dataclasses import dataclass

from coetus.shared.domain.events import DomainEvent

CRITERION_FAILED = "CriterionFailed"


@dataclass(frozen=True)
class CriterionFailed(DomainEvent):
    """Hecho ocurrido cuando el criterio de una unidad no pasa."""

    @classmethod
    def for_unit(
        cls,
        execution_id: str,
        contract_id: str,
        unit_id: str,
        reason: str,
        criterion_log: str,
    ) -> "CriterionFailed":
        """Crea el evento del criterio fallido de una unidad."""
        return cls.create(
            event_type=CRITERION_FAILED,
            aggregate_id=execution_id,
            aggregate_type="Execution",
            payload={
                "contract_id": contract_id,
                "unit_id": unit_id,
                "reason": reason,
                "criterion_log": criterion_log,
            },
        )
