"""DTO de salida del borrador: la tarea, el equipo, el plan y sus problemas."""
from dataclasses import dataclass

from coetus.execution.application.dtos.unit_draft import InterfaceDraft, UnitDraft
from coetus.execution.domain.value_objects.contract_problem import ContractProblem


@dataclass(frozen=True)
class ProblemResult:
    """Vista de un problema del borrador."""

    rule: str
    unit_id: str
    artifact: str
    detail: str

    @classmethod
    def from_problem(cls, problem: ContractProblem) -> "ProblemResult":
        """Convierte el problema de dominio en DTO."""
        return cls(
            rule=problem.rule,
            unit_id=problem.unit_id,
            artifact=problem.artifact,
            detail=problem.detail,
        )


@dataclass(frozen=True)
class ContractDraftResult:
    """Vista completa del borrador: la tarea, el equipo, el plan y sus problemas."""

    task_id: str
    team_id: str
    member_ids: list[str]
    units: list[UnitDraft]
    interfaces: list[InterfaceDraft]
    problems: list[ProblemResult]

    @property
    def valid(self) -> bool:
        """Un borrador es válido cuando no incumple ninguna regla."""
        return not self.problems
