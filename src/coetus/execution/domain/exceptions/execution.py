"""Excepciones de dominio del módulo execution (la ejecución)."""
from coetus.shared.domain.exceptions import (
    EntityNotFoundError,
    InvalidStateError,
    ValidationError,
)


class ExecutionNotFoundError(EntityNotFoundError):
    """Se busca una ejecución que no existe."""

    def __init__(self, execution_id: str) -> None:
        super().__init__(f"ejecución no encontrada: {execution_id}")
        self.execution_id = execution_id


class ExecutionAlreadyStartedError(InvalidStateError):
    """La ejecución no admite la operación en su estado actual."""

    def __init__(self, execution_id: str) -> None:
        super().__init__(f"la ejecución {execution_id} ya no admite esa operación")
        self.execution_id = execution_id


class UnknownUnitError(ValidationError):
    """La unidad no está en el plan de la ejecución."""

    def __init__(self, unit_id: str) -> None:
        super().__init__(f"la unidad {unit_id} no está en el plan de la ejecución")
        self.unit_id = unit_id


class EmptyOutcomeUnitError(ValidationError):
    """El resultado no declara unidad."""

    def __init__(self, unit_id: str) -> None:
        super().__init__(f"el resultado no puede quedarse sin unidad: {unit_id!r}")
        self.unit_id = unit_id


class EmptyFailureReasonError(ValidationError):
    """Una unidad fallida sin motivo."""

    def __init__(self, unit_id: str) -> None:
        super().__init__(f"la unidad fallida {unit_id} necesita un motivo")
        self.unit_id = unit_id


class EmptyEscalationReasonError(ValidationError):
    """Una unidad escalada sin motivo."""

    def __init__(self, unit_id: str) -> None:
        super().__init__(f"la unidad escalada {unit_id} necesita un motivo")
        self.unit_id = unit_id


class DuplicateUnitOutcomeError(ValidationError):
    """Ya hay un resultado para esa unidad."""

    def __init__(self, unit_id: str) -> None:
        super().__init__(f"la unidad {unit_id} ya tiene un resultado")
        self.unit_id = unit_id


class InvalidWorkspacePathError(ValidationError):
    """El workspace o la ruta de un artefacto no es válido."""

    def __init__(self, value: str) -> None:
        super().__init__(f"ruta de workspace inválida: {value!r}")
        self.value = value
