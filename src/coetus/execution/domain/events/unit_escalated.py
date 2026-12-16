"""Evento de dominio emitido al escalar una unidad al humano."""
from dataclasses import dataclass

from coetus.shared.domain.events import DomainEvent

UNIT_ESCALATED = "UnitEscalated"


@dataclass(frozen=True)
class UnitEscalated(DomainEvent):
    """Hecho ocurrido cuando una unidad para y espera una decisión humana."""

    @classmethod
    def for_unit(
        cls,
        execution_id: str,
        contract_id: str,
        unit_id: str,
        reason: str,
    ) -> "UnitEscalated":
        """Crea el evento de escalada de una unidad con su motivo."""
        return cls.create(
            event_type=UNIT_ESCALATED,
            aggregate_id=execution_id,
            aggregate_type="Execution",
            payload={
                "contract_id": contract_id,
                "unit_id": unit_id,
                "reason": reason,
            },
        )
