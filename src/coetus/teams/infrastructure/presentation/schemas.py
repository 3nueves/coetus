"""Schemas Pydantic del módulo teams."""
from pydantic import BaseModel, Field

from coetus.teams.application.dtos.assignment_dto import (
    AssignmentDTO,
    CloneDTO,
    TaskAssignmentDTO,
)
from coetus.teams.application.dtos.team_result import TeamResult


class ComposeTeamRequest(BaseModel):
    """Tarea para la que se compone el equipo."""

    task_id: str = Field(
        ...,
        min_length=1,
        max_length=36,
        examples=["7d444840-9dc0-11d1-b245-5ffdce74fad2"],
    )


class CandidateScoreResponse(BaseModel):
    """Puntuación de un candidato evaluado por el greedy."""

    agent_id: str
    agent_name: str
    level: str
    agent_level: str
    score: float
    selected: bool


class TeamMemberResponse(BaseModel):
    """Miembro elegido del equipo y la cobertura que aporta."""

    agent_id: str
    agent_name: str
    level: str
    coverage: float
    hard: str
    medium: str
    soft: str


class TeamScoreResponse(BaseModel):
    """Números del score del equipo."""

    coverage_hard: float
    coverage_medium: float
    coverage_soft: float
    coverage: float
    conviviality: float
    total: float


class TeamExplanationResponse(BaseModel):
    """Explicación del equipo construida por plantilla."""

    headline: str
    lines: list[str]


class TeamResponse(BaseModel):
    """Equipo compuesto, su puntuación y el porqué."""

    team_id: str
    task_id: str
    members: list[TeamMemberResponse]
    score: TeamScoreResponse
    candidates: list[CandidateScoreResponse]
    explanation: TeamExplanationResponse

    @classmethod
    def from_dto(cls, dto: TeamResult) -> "TeamResponse":
        """Convierte el DTO en respuesta HTTP."""
        return cls(
            team_id=dto.team_id,
            task_id=dto.task_id,
            members=[
                TeamMemberResponse(
                    agent_id=member.agent_id,
                    agent_name=member.agent_name,
                    level=member.level,
                    coverage=member.coverage,
                    hard=member.hard,
                    medium=member.medium,
                    soft=member.soft,
                )
                for member in dto.members
            ],
            score=TeamScoreResponse(
                coverage_hard=dto.score.coverage_hard,
                coverage_medium=dto.score.coverage_medium,
                coverage_soft=dto.score.coverage_soft,
                coverage=dto.score.coverage,
                conviviality=dto.score.conviviality,
                total=dto.score.total,
            ),
            candidates=[
                CandidateScoreResponse(
                    agent_id=candidate.agent_id,
                    agent_name=candidate.agent_name,
                    level=candidate.level,
                    agent_level=candidate.agent_level,
                    score=candidate.score,
                    selected=candidate.selected,
                )
                for candidate in dto.candidates
            ],
            explanation=TeamExplanationResponse(
                headline=dto.explanation.headline,
                lines=list(dto.explanation.lines),
            ),
        )


class CloneResponse(BaseModel):
    """Clon que se usó para colocar una tarea must."""

    agent_id: str
    agent_name: str
    cloned_from_agent_id: str

    @classmethod
    def from_dto(cls, dto: CloneDTO) -> "CloneResponse":
        """Convierte el DTO en respuesta HTTP."""
        return cls(
            agent_id=dto.agent_id,
            agent_name=dto.agent_name,
            cloned_from_agent_id=dto.cloned_from_agent_id,
        )


class TaskAssignmentResponse(BaseModel):
    """Reparto de una tarea: su equipo con su porqué o el motivo por el que no se pudo."""

    task_id: str
    task_title: str
    criticity: str
    team_id: str | None
    members: list[TeamMemberResponse]
    score: TeamScoreResponse | None
    explanation: TeamExplanationResponse | None
    clone: CloneResponse | None
    reason: str | None

    @classmethod
    def from_dto(cls, dto: TaskAssignmentDTO) -> "TaskAssignmentResponse":
        """Convierte el DTO en respuesta HTTP."""
        return cls(
            task_id=dto.task_id,
            task_title=dto.task_title,
            criticity=dto.criticity,
            team_id=dto.team_id,
            members=[
                TeamMemberResponse(
                    agent_id=member.agent_id,
                    agent_name=member.agent_name,
                    level=member.level,
                    coverage=member.coverage,
                    hard=member.hard,
                    medium=member.medium,
                    soft=member.soft,
                )
                for member in dto.members
            ],
            score=(
                TeamScoreResponse(
                    coverage_hard=dto.score.coverage_hard,
                    coverage_medium=dto.score.coverage_medium,
                    coverage_soft=dto.score.coverage_soft,
                    coverage=dto.score.coverage,
                    conviviality=dto.score.conviviality,
                    total=dto.score.total,
                )
                if dto.score is not None
                else None
            ),
            explanation=(
                TeamExplanationResponse(
                    headline=dto.explanation.headline,
                    lines=list(dto.explanation.lines),
                )
                if dto.explanation is not None
                else None
            ),
            clone=CloneResponse.from_dto(dto.clone) if dto.clone is not None else None,
            reason=dto.reason,
        )


class AssignmentResponse(BaseModel):
    """Resultado del reparto global: una entrada por tarea, en el orden del reparto."""

    assignments: list[TaskAssignmentResponse]

    @classmethod
    def from_dto(cls, dto: AssignmentDTO) -> "AssignmentResponse":
        """Convierte el DTO en respuesta HTTP."""
        return cls(
            assignments=[
                TaskAssignmentResponse.from_dto(assignment)
                for assignment in dto.assignments
            ]
        )
