"""Caso de uso que crea el contrato de una tarea a partir de su equipo."""
from datetime import datetime, timezone
from uuid import uuid4

from coetus.execution.application.dtos.contract_result import ContractResult
from coetus.execution.application.dtos.unit_draft import InterfaceDraft, UnitDraft
from coetus.execution.application.interfaces.contract_repository import ContractRepository
from coetus.execution.application.interfaces.task_reader import TaskReader
from coetus.execution.application.interfaces.team_reader import TeamReader
from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.entities.contract import Contract
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.exceptions.contract import TaskNotComposedError
from coetus.execution.domain.value_objects.artifact_status import FREE_STATUS, ArtifactStatus
from coetus.execution.domain.value_objects.interface_declaration import InterfaceDeclaration
from coetus.execution.domain.value_objects.unit_status import PENDING_UNIT_STATUS, UnitStatus
from coetus.shared.application.interfaces.event_bus import EventBus
from coetus.tasks.domain.exceptions.task import TaskNotFoundError


class CreateContract:
    """Reparte el trabajo en unidades y crea el contrato de la tarea."""

    def __init__(
        self,
        task_reader: TaskReader | None = None,
        team_reader: TeamReader | None = None,
        contract_repository: ContractRepository | None = None,
        event_bus: EventBus | None = None,
    ) -> None:
        self._task_reader = task_reader
        self._team_reader = team_reader
        self._contract_repo = contract_repository
        self._event_bus = event_bus

    async def execute(
        self,
        task_id: str,
        units: list[UnitDraft],
        interfaces: list[InterfaceDraft],
    ) -> ContractResult:
        """Crea el contrato de la tarea con sus unidades e interfaces."""
        task = await self._task_reader.find_task(task_id)
        if task is None:
            raise TaskNotFoundError(task_id)
        team = await self._team_reader.find_team_for_task(task_id)
        if team is None:
            raise TaskNotComposedError(task_id)
        now = datetime.now(timezone.utc)
        contract = Contract(
            id=str(uuid4()),
            task_id=task_id,
            team_id=team.id,
            member_ids=list(team.member_ids),
            units=[
                Unit(
                    id=draft.id,
                    title=draft.title,
                    agent_id=draft.agent_id,
                    artifacts=[
                        Artifact(
                            path=path,
                            unit_id=draft.id,
                            status=ArtifactStatus(FREE_STATUS),
                        )
                        for path in draft.artifacts
                    ],
                    depends_on=list(draft.depends_on),
                    criterion=draft.criterion,
                    status=UnitStatus(PENDING_UNIT_STATUS),
                )
                for draft in units
            ],
            interfaces=[
                InterfaceDeclaration(
                    signature=interface.signature,
                    produces=interface.produces,
                    consumes=interface.consumes,
                    artifact=interface.artifact or "",
                )
                for interface in interfaces
            ],
            handoff_log=[],
            created_at=now,
            updated_at=now,
        )
        await self._contract_repo.save(contract)
        return ContractResult.from_entity(contract)
