"""Caso de uso que reparte en una sola operación todas las tareas sin equipo."""
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

from coetus.agents.domain.entities.agent import Agent
from coetus.shared.application.interfaces.event_bus import EventBus
from coetus.tasks.domain.entities.task import Task
from coetus.tasks.domain.value_objects.required_profile import RequiredProfile
from coetus.teams.application.dtos.assignment_dto import (
    AssignmentDTO,
    CloneDTO,
    TaskAssignmentDTO,
)
from coetus.teams.application.dtos.backlog_task import BacklogTask
from coetus.teams.application.dtos.team_result import TeamResult
from coetus.teams.application.interfaces.agent_catalog import AgentCatalog
from coetus.teams.application.interfaces.agent_cloner import AgentCloner
from coetus.teams.application.interfaces.task_backlog import TaskBacklog
from coetus.teams.application.interfaces.team_repository import TeamRepository
from coetus.teams.domain.entities.team import Team
from coetus.teams.domain.events.team_composed import TeamComposed
from coetus.teams.domain.exceptions.team import (
    CoveringAgentsBusyError,
    UncoveredHardArchetypeError,
)
from coetus.teams.domain.services.affinity import (
    NO_MATCH_SCORE,
    best_level_coverage,
    coverage,
)
from coetus.teams.domain.services.composition import compose_team
from coetus.teams.domain.value_objects.candidate_score import CandidateScore

CRITICITY_RANK = {"must": 0, "should": 1, "could": 2}
CLONE_NAME_TEMPLATE = "{name} (clon {ordinal})"
HARD_LEVEL = "hard"


def candidate_count(required: RequiredProfile, agents: list[Agent]) -> int:
    """Cuenta los agentes que cubren el nivel hard requerido."""
    return sum(
        1
        for agent in agents
        if best_level_coverage(required, agent.profile, HARD_LEVEL)[1] > NO_MATCH_SCORE
    )


def order_backlog(
    backlog: list[BacklogTask],
    candidate_counts: dict[str, int],
) -> list[BacklogTask]:
    """Ordena el backlog: criticidad, dependencias y menos candidatos primero."""
    by_id = {entry.task.id: entry for entry in backlog}
    ids = set(by_id)
    dependencies = {
        entry.task.id: sorted({dep for dep in entry.dependencies if dep in ids})
        for entry in backlog
    }
    dependents: dict[str, list[str]] = {task_id: [] for task_id in ids}
    indegree: dict[str, int] = {}
    for task_id, deps in dependencies.items():
        indegree[task_id] = len(deps)
        for dep in deps:
            dependents[dep].append(task_id)

    def sort_key(task_id: str) -> tuple[int, int, str]:
        entry = by_id[task_id]
        return (
            CRITICITY_RANK.get(entry.task.criticity.value, len(CRITICITY_RANK)),
            candidate_counts.get(task_id, 0),
            task_id,
        )

    ready = sorted((task_id for task_id in ids if indegree[task_id] == 0), key=sort_key)
    ordered: list[BacklogTask] = []
    while ready:
        task_id = ready.pop(0)
        ordered.append(by_id[task_id])
        for child in dependents[task_id]:
            indegree[child] -= 1
            if indegree[child] == 0:
                ready.append(child)
        ready.sort(key=sort_key)

    placed = {entry.task.id for entry in ordered}
    for task_id in sorted(ids - placed, key=sort_key):
        ordered.append(by_id[task_id])
    return ordered


@dataclass(frozen=True)
class AssignmentPlan:
    """Resultado del reparto de una tarea: su equipo, su clon o su motivo."""

    task: Task
    team: Team | None
    candidate_scores: list[CandidateScore]
    clone: Agent | None
    clone_source_id: str | None
    reason: str | None


def best_clone_source(required: RequiredProfile, agents: list[Agent]) -> Agent | None:
    """Elige el mejor agente del catálogo original que cubre el hard requerido."""
    sources = [
        agent
        for agent in agents
        if best_level_coverage(required, agent.profile, HARD_LEVEL)[1] > NO_MATCH_SCORE
    ]
    if not sources:
        return None
    return min(
        sources,
        key=lambda agent: (
            -best_level_coverage(required, agent.profile, HARD_LEVEL)[1],
            -coverage(required, agent.profile),
            agent.id,
        ),
    )


def plan_assignments(
    ordered_backlog: list[BacklogTask],
    agents: list[Agent],
    now: datetime,
) -> list[AssignmentPlan]:
    """Reparte el backlog en orden, reservando agentes y clonando solo si la tarea es must."""
    original = list(agents)
    effective = {agent.id: agent for agent in agents}
    taken: set[str] = set()
    clone_ordinals: dict[str, int] = {}
    plans: list[AssignmentPlan] = []

    for entry in ordered_backlog:
        task = entry.task
        required = task.required_profile
        clone: Agent | None = None
        clone_source_id: str | None = None
        free = [agent for agent in effective.values() if agent.id not in taken]

        if task.criticity.value == "must" and candidate_count(required, free) == 0:
            source = best_clone_source(required, original)
            if source is not None:
                clone_ordinals[source.id] = clone_ordinals.get(source.id, 0) + 1
                clone = Agent(
                    id=str(uuid4()),
                    name=CLONE_NAME_TEMPLATE.format(
                        name=source.name,
                        ordinal=clone_ordinals[source.id],
                    ),
                    profile=source.profile,
                    created_at=now,
                    updated_at=now,
                )
                effective[clone.id] = clone
                clone_source_id = source.id
                free = [agent for agent in effective.values() if agent.id not in taken]

        try:
            team, candidate_scores = compose_team(required, free)
        except UncoveredHardArchetypeError as error:
            reason = (
                str(CoveringAgentsBusyError(required.hard.value))
                if candidate_count(required, original) > 0
                else str(error)
            )
            plans.append(
                AssignmentPlan(
                    task=task,
                    team=None,
                    candidate_scores=[],
                    clone=clone,
                    clone_source_id=clone_source_id,
                    reason=reason,
                )
            )
            continue

        taken.update(team.member_ids)
        plans.append(
            AssignmentPlan(
                task=task,
                team=team,
                candidate_scores=candidate_scores,
                clone=clone,
                clone_source_id=clone_source_id,
                reason=None,
            )
        )

    return plans


class AssignTeams:
    """Reparte en una sola operación todas las tareas del backlog sin equipo."""

    def __init__(
        self,
        task_backlog: TaskBacklog,
        agent_catalog: AgentCatalog,
        agent_cloner: AgentCloner,
        team_repository: TeamRepository,
        event_bus: EventBus | None = None,
    ) -> None:
        self._task_backlog = task_backlog
        self._agent_catalog = agent_catalog
        self._agent_cloner = agent_cloner
        self._team_repo = team_repository
        self._event_bus = event_bus

    async def execute(self) -> AssignmentDTO:
        """Reparte el backlog, guarda cada equipo y publica TeamComposed por cada uno."""
        backlog = await self._task_backlog.list_backlog()
        assigned_task_ids = await self._team_repo.list_assigned_task_ids()
        agents = await self._agent_catalog.list_agents()
        pending = [entry for entry in backlog if entry.task.id not in assigned_task_ids]
        candidate_counts = {
            entry.task.id: candidate_count(entry.task.required_profile, agents)
            for entry in pending
        }
        ordered = order_backlog(pending, candidate_counts)
        plans = plan_assignments(ordered, agents, datetime.now(timezone.utc))
        effective = list(agents) + [
            plan.clone for plan in plans if plan.clone is not None
        ]

        assignments: list[TaskAssignmentDTO] = []
        for plan in plans:
            if plan.clone is not None:
                await self._agent_cloner.save_clone(plan.clone)
            clone_dto = (
                CloneDTO(
                    agent_id=plan.clone.id,
                    agent_name=plan.clone.name,
                    cloned_from_agent_id=plan.clone_source_id,
                )
                if plan.clone is not None
                else None
            )
            if plan.team is None:
                assignments.append(
                    TaskAssignmentDTO(
                        task_id=plan.task.id,
                        task_title=plan.task.title,
                        criticity=plan.task.criticity.value,
                        team_id=None,
                        members=[],
                        score=None,
                        explanation=None,
                        clone=clone_dto,
                        reason=plan.reason,
                    )
                )
                continue

            await self._team_repo.save(plan.team, plan.task.id)
            if self._event_bus is not None:
                await self._event_bus.publish(
                    TeamComposed.for_team(
                        team_id=plan.team.id,
                        task_id=plan.task.id,
                        member_ids=plan.team.member_ids,
                        total_score=plan.team.score.total,
                    )
                )
            result = TeamResult.from_composition(
                task=plan.task,
                team=plan.team,
                agents=effective,
                candidate_scores=plan.candidate_scores,
            )
            assignments.append(
                TaskAssignmentDTO(
                    task_id=plan.task.id,
                    task_title=plan.task.title,
                    criticity=plan.task.criticity.value,
                    team_id=result.team_id,
                    members=result.members,
                    score=result.score,
                    explanation=result.explanation,
                    clone=clone_dto,
                    reason=None,
                )
            )

        return AssignmentDTO(assignments=assignments)
