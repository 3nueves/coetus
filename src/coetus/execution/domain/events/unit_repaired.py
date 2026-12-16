"""Evento de dominio emitido al aplicar un nivel de reparación a una unidad."""
from dataclasses import dataclass

from coetus.shared.domain.events import DomainEvent

UNIT_REPAIRED = "UnitRepaired"


@dataclass(frozen=True)
class UnitRepaired(DomainEvent):
    """Hecho ocurrido cuando una unidad se reintenta con un nivel de reparación."""

    @classmethod
    def for_unit(
        cls,
        execution_id: str,
        contract_id: str,
        unit_id: str,
        level: str,
        agent_id: str,
    ) -> "UnitRepaired":
        """Crea el evento de reparación de una unidad con su nivel y su agente."""
        return cls.create(
            event_type=UNIT_REPAIRED,
            aggregate_id=execution_id,
            aggregate_type="Execution",
            payload={
                "contract_id": contract_id,
                "unit_id": unit_id,
                "level": level,
                "agent_id": agent_id,
            },
        )
