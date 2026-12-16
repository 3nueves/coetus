"""Evento de dominio emitido al terminar una ejecución."""
from dataclasses import dataclass

from coetus.shared.domain.events import DomainEvent

EXECUTION_FINISHED = "ExecutionFinished"


@dataclass(frozen=True)
class ExecutionFinished(DomainEvent):
    """Hecho ocurrido cuando la ejecución cierra su plan."""

    @classmethod
    def for_execution(
        cls,
        execution_id: str,
        contract_id: str,
        status: str,
        delivered: int,
        failed: int,
    ) -> "ExecutionFinished":
        """Crea el evento de cierre de una ejecución."""
        return cls.create(
            event_type=EXECUTION_FINISHED,
            aggregate_id=execution_id,
            aggregate_type="Execution",
            payload={
                "contract_id": contract_id,
                "status": status,
                "delivered": delivered,
                "failed": failed,
            },
        )
