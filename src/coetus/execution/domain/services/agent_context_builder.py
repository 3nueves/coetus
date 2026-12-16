"""Servicio puro: construye el contexto cerrado de una unidad."""
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.value_objects.agent_context import AgentContext
from coetus.execution.domain.value_objects.interface_declaration import InterfaceDeclaration


def build_agent_context(
    unit: Unit,
    interfaces: list[InterfaceDeclaration],
    agent_id: str | None = None,
    previous_error: str | None = None,
) -> AgentContext:
    """Construye el contexto de una unidad: solo lo suyo y las interfaces que toca.

    `agent_id` es el agente efectivo del intento (N2 o N3); el declarado en la unidad
    sigue siendo el del contrato. `previous_error` es el log del criterio del intento
    anterior de esta misma unidad.
    """
    return AgentContext(
        unit_id=unit.id,
        title=unit.title,
        agent_id=agent_id if agent_id is not None else unit.agent_id,
        artifacts=unit.artifact_paths(),
        criterion=unit.criterion,
        interfaces=[
            interface
            for interface in interfaces
            if interface.produces == unit.id or interface.consumes == unit.id
        ],
        previous_error=previous_error,
    )
