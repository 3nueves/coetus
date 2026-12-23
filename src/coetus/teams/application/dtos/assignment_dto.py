"""DTOs del reparto global: una entrada por tarea, con su equipo o su motivo."""
from dataclasses import dataclass

from coetus.teams.application.dtos.team_explanation import TeamExplanation
from coetus.teams.application.dtos.team_result import TeamMemberResult, TeamScoreResult


@dataclass(frozen=True)
class CloneDTO:
    """Datos del clon que se usó para colocar una tarea must."""

    agent_id: str
    agent_name: str
    cloned_from_agent_id: str


@dataclass(frozen=True)
class TaskAssignmentDTO:
    """Reparto de una tarea: su equipo (con su porqué) o el motivo por el que no se pudo."""

    task_id: str
    task_title: str
    criticity: str
    team_id: str | None
    members: list[TeamMemberResult]
    score: TeamScoreResult | None
    explanation: TeamExplanation | None
    clone: CloneDTO | None
    reason: str | None


@dataclass(frozen=True)
class AssignmentDTO:
    """Resultado del reparto global: una entrada por tarea, en el orden del reparto."""

    assignments: list[TaskAssignmentDTO]
