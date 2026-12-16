"""DTO del equipo compuesto, su puntuación y los candidatos evaluados."""
from dataclasses import dataclass

from coetus.agents.domain.entities.agent import Agent
from coetus.tasks.domain.entities.task import Task
from coetus.teams.application.dtos.team_explanation import TeamExplanation
from coetus.teams.domain.entities.team import Team
from coetus.teams.domain.value_objects.candidate_score import CandidateScore


@dataclass(frozen=True)
class CandidateScoreResult:
    """Puntuación de un candidato evaluado por el greedy."""

    agent_id: str
    agent_name: str
    level: str
    agent_level: str
    score: float
    selected: bool


@dataclass(frozen=True)
class TeamMemberResult:
    """Miembro elegido del equipo y la cobertura que aporta."""

    agent_id: str
    agent_name: str
    level: str
    coverage: float
    hard: str
    medium: str
    soft: str


@dataclass(frozen=True)
class TeamScoreResult:
    """Números del score del equipo."""

    coverage_hard: float
    coverage_medium: float
    coverage_soft: float
    coverage: float
    conviviality: float
    total: float


@dataclass(frozen=True)
class TeamResult:
    """Vista del equipo compuesto para la capa de presentación."""

    team_id: str
    task_id: str
    members: list[TeamMemberResult]
    score: TeamScoreResult
    candidates: list[CandidateScoreResult]
    explanation: TeamExplanation

    @classmethod
    def from_composition(
        cls,
        task: Task,
        team: Team,
        agents: list[Agent],
        candidate_scores: list[CandidateScore],
    ) -> "TeamResult":
        """Construye el DTO a partir de la composición y del catálogo consultado."""
        agents_by_id = {agent.id: agent for agent in agents}
        selected = [candidate for candidate in candidate_scores if candidate.selected]
        members = []
        for candidate in selected:
            agent = agents_by_id[candidate.agent_id]
            members.append(
                TeamMemberResult(
                    agent_id=agent.id,
                    agent_name=agent.name,
                    level=candidate.level,
                    coverage=candidate.score,
                    hard=agent.profile.hard.value,
                    medium=agent.profile.medium.value,
                    soft=agent.profile.soft.value,
                )
            )
        return cls(
            team_id=team.id,
            task_id=task.id,
            members=members,
            score=TeamScoreResult(
                coverage_hard=team.score.coverage_hard,
                coverage_medium=team.score.coverage_medium,
                coverage_soft=team.score.coverage_soft,
                coverage=team.score.coverage,
                conviviality=team.score.conviviality,
                total=team.score.total,
            ),
            candidates=[
                CandidateScoreResult(
                    agent_id=candidate.agent_id,
                    agent_name=candidate.agent_name,
                    level=candidate.level,
                    agent_level=candidate.agent_level,
                    score=candidate.score,
                    selected=candidate.selected,
                )
                for candidate in candidate_scores
            ],
            explanation=TeamExplanation.build(
                task_title=task.title,
                required=task.required_profile,
                criticity=task.criticity.value,
                selected=selected,
                score=team.score,
            ),
        )
