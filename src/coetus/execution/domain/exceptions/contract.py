"""Excepciones de dominio del módulo execution (el contrato)."""
from coetus.shared.domain.exceptions import (
    DomainException,
    EntityNotFoundError,
    InvalidStateError,
    ValidationError,
)


class ContractNotFoundError(EntityNotFoundError):
    """Se busca un contrato que no existe."""

    def __init__(self, contract_id: str) -> None:
        super().__init__(f"contrato no encontrado: {contract_id}")
        self.contract_id = contract_id


class UnitNotFoundError(EntityNotFoundError):
    """Se busca una unidad que no existe en el contrato."""

    def __init__(self, unit_id: str) -> None:
        super().__init__(f"unidad no encontrada: {unit_id}")
        self.unit_id = unit_id


class EmptyContractError(ValidationError):
    """El contrato no declara ninguna unidad."""

    def __init__(self) -> None:
        super().__init__("el contrato no declara ninguna unidad")


class DuplicateUnitError(ValidationError):
    """Dos unidades del contrato comparten identificador."""

    def __init__(self, unit_id: str) -> None:
        super().__init__(f"id de unidad repetido: {unit_id}")
        self.unit_id = unit_id


class EmptyCriterionError(ValidationError):
    """El título o el criterio de una unidad está vacío."""

    def __init__(self, unit_id: str) -> None:
        super().__init__(f"el título y el criterio de la unidad no pueden estar vacíos: {unit_id}")
        self.unit_id = unit_id


class EmptyArtifactPathError(ValidationError):
    """El artefacto no tiene ruta."""

    def __init__(self, path: str) -> None:
        super().__init__(f"la ruta del artefacto no puede estar vacía: {path!r}")
        self.path = path


class UnitAgentNotInTeamError(ValidationError):
    """El agente de una unidad no pertenece al equipo de la tarea."""

    def __init__(self, unit_id: str, agent_id: str) -> None:
        super().__init__(f"el agente {agent_id} de la unidad {unit_id} no está en el equipo")
        self.unit_id = unit_id
        self.agent_id = agent_id


class DuplicateArtifactOwnerError(ValidationError):
    """Un artefacto aparece en más de una unidad."""

    def __init__(self, path: str) -> None:
        super().__init__(f"el artefacto {path} tiene más de un dueño")
        self.path = path


class UnknownDependencyError(ValidationError):
    """Una unidad depende de un id que no está en el contrato o de sí misma."""

    def __init__(self, unit_id: str, dependency_id: str) -> None:
        super().__init__(
            f"la unidad {unit_id} depende de {dependency_id}, que no está en el contrato"
        )
        self.unit_id = unit_id
        self.dependency_id = dependency_id


class CyclicDependencyError(ValidationError):
    """Las dependencias del contrato forman un ciclo."""

    def __init__(self, unit_id: str) -> None:
        super().__init__(f"las dependencias forman un ciclo en la unidad {unit_id}")
        self.unit_id = unit_id


class UnknownInterfaceUnitError(ValidationError):
    """Una interfaz referencia una unidad que no está en el contrato."""

    def __init__(self, unit_id: str) -> None:
        super().__init__(f"la interfaz referencia una unidad que no está en el contrato: {unit_id}")
        self.unit_id = unit_id


class InterfaceArtifactNotOwnedError(ValidationError):
    """El artefacto declarado en una interfaz no pertenece a la unidad que la produce."""

    def __init__(self, unit_id: str, path: str) -> None:
        super().__init__(
            f"la unidad {unit_id} no posee el artefacto {path} que declara su interfaz"
        )
        self.unit_id = unit_id
        self.path = path


class UnitNotReservedError(InvalidStateError):
    """Se entrega una unidad que tiene artefactos sin reservar."""

    def __init__(self, unit_id: str) -> None:
        super().__init__(f"la unidad {unit_id} tiene artefactos que no están reservados")
        self.unit_id = unit_id


class ArtifactNotOwnedError(DomainException):
    """Se intenta escribir un artefacto que no pertenece a la unidad."""

    def __init__(self, unit_id: str, path: str) -> None:
        super().__init__(f"la unidad {unit_id} no posee el artefacto {path}")
        self.unit_id = unit_id
        self.path = path


class ArtifactAlreadyReservedError(DomainException):
    """Se reserva un artefacto que ya está reservado."""

    def __init__(self, path: str) -> None:
        super().__init__(f"el artefacto {path} ya está reservado")
        self.path = path


class ArtifactAlreadyDeliveredError(DomainException):
    """Se reserva un artefacto que ya está entregado."""

    def __init__(self, path: str) -> None:
        super().__init__(f"el artefacto {path} ya está entregado")
        self.path = path


class UnitAlreadyDeliveredError(DomainException):
    """Se entrega una unidad ya entregada."""

    def __init__(self, unit_id: str) -> None:
        super().__init__(f"la unidad {unit_id} ya está entregada")
        self.unit_id = unit_id


class TaskNotComposedError(DomainException):
    """La tarea no tiene ningún equipo compuesto."""

    def __init__(self, task_id: str) -> None:
        super().__init__(f"la tarea {task_id} no tiene ningún equipo compuesto")
        self.task_id = task_id
