"""Caso de uso que compone el equipo de una tarea."""
from coetus.shared.application.interfaces.event_bus import EventBus
from coetus.tasks.domain.exceptions.task import TaskNotFoundError
from coetus.teams.application.dtos.team_result import TeamResult
from coetus.teams.application.interfaces.agent_catalog import AgentCatalog
from coetus.teams.application.interfaces.task_reader import TaskReader
from coetus.teams.application.interfaces.team_repository import TeamRepository
from coetus.teams.domain.events.team_composed import TeamComposed
from coetus.teams.domain.services.composition import compose_team


class ComposeTeam:
    """Lee la tarea, elige el equipo por afinidad y explica el porqué."""

    def __init__(
        self,
        task_reader: TaskReader | None = None,
        agent_catalog: AgentCatalog | None = None,
        team_repository: TeamRepository | None = None,
        event_bus: EventBus | None = None,
    ) -> None:
        self._task_reader = task_reader
        self._agent_catalog = agent_catalog
        self._team_repo = team_repository
        self._event_bus = event_bus

    async def execute(self, task_id: str) -> TeamResult:
        """Compone el equipo de la tarea y lo guarda asociado a ella."""
        task = await self._task_reader.find_task(task_id)
        if task is None:
            raise TaskNotFoundError(task_id)
        agents = await self._agent_catalog.list_agents()
        team, candidate_scores = compose_team(task.required_profile, agents)
        await self._team_repo.save(team, task_id)
        if self._event_bus is not None:
            await self._event_bus.publish(
                TeamComposed.for_team(
                    team_id=team.id,
                    task_id=task_id,
                    member_ids=team.member_ids,
                    total_score=team.score.total,
                )
            )
        return TeamResult.from_composition(
            task=task,
            team=team,
            agents=agents,
            candidate_scores=candidate_scores,
        )
