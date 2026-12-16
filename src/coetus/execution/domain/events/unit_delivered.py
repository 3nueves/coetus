"""Evento de dominio emitido al entregar una unidad."""
from dataclasses import dataclass

from coetus.shared.domain.events import DomainEvent

UNIT_DELIVERED = "UnitDelivered"


@dataclass(frozen=True)
class UnitDelivered(DomainEvent):
    """Hecho ocurrido cuando una unidad queda entregada."""

    @classmethod
    def for_unit(
        cls,
        contract_id: str,
        unit_id: str,
        agent_id: str,
        paths: list[str],
        handoff_line: str,
    ) -> "UnitDelivered":
        """Crea el evento de entrega de una unidad."""
        return cls.create(
            event_type=UNIT_DELIVERED,
            aggregate_id=contract_id,
            aggregate_type="Contract",
            payload={
                "unit_id": unit_id,
                "agent_id": agent_id,
                "paths": list(paths),
                "handoff_line": handoff_line,
            },
        )
