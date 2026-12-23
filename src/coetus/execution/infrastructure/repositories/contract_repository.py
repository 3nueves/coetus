"""Repositorio SQLAlchemy del contrato y su registro de artefactos."""
from collections.abc import Sequence
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from coetus.execution.application.dtos.unit_title_dto import UnitTitleDTO
from coetus.execution.application.interfaces.contract_repository import ContractRepository
from coetus.execution.domain.entities.artifact import Artifact
from coetus.execution.domain.entities.contract import Contract
from coetus.execution.domain.entities.unit import Unit
from coetus.execution.domain.value_objects.artifact_status import (
    DELIVERED_STATUS,
    FREE_STATUS,
    RESERVED_STATUS,
    ArtifactStatus,
)
from coetus.execution.domain.value_objects.interface_declaration import InterfaceDeclaration
from coetus.execution.domain.value_objects.unit_status import (
    DELIVERED_UNIT_STATUS,
    UnitStatus,
)
from coetus.execution.infrastructure.persistence.models import (
    ContractArtifactModel,
    ContractModel,
    ContractUnitModel,
)


class SQLAlchemyContractRepository(ContractRepository):
    """Guarda y recupera contratos y aplica las transiciones del registro."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, contract: Contract) -> None:
        """Inserta el contrato, sus unidades y sus artefactos."""
        self._session.add(
            ContractModel(
                id=contract.id,
                task_id=contract.task_id,
                team_id=contract.team_id,
                member_ids=list(contract.member_ids),
                interfaces=[
                    {
                        "signature": interface.signature,
                        "produces": interface.produces,
                        "consumes": interface.consumes,
                        "artifact": interface.artifact,
                    }
                    for interface in contract.interfaces
                ],
                handoff_log=list(contract.handoff_log),
                created_at=contract.created_at,
                updated_at=contract.updated_at,
            )
        )
        for position, unit in enumerate(contract.units):
            self._session.add(
                ContractUnitModel(
                    id=str(uuid4()),
                    contract_id=contract.id,
                    unit_id=unit.id,
                    title=unit.title,
                    agent_id=unit.agent_id,
                    depends_on=list(unit.depends_on),
                    criterion=unit.criterion,
                    status=unit.status.value,
                    position=position,
                )
            )
            for artifact in unit.artifacts:
                self._session.add(
                    ContractArtifactModel(
                        id=str(uuid4()),
                        contract_id=contract.id,
                        unit_id=unit.id,
                        path=artifact.path,
                        status=artifact.status.value,
                    )
                )
        await self._session.flush()

    async def find_by_id(self, contract_id: str) -> Contract | None:
        """Reconstruye el agregado completo del contrato."""
        stmt = select(ContractModel).where(ContractModel.id == contract_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        if model is None:
            return None
        units = await self._load_units(contract_id)
        return Contract(
            id=model.id,
            task_id=model.task_id,
            team_id=model.team_id,
            member_ids=list(model.member_ids),
            units=units,
            interfaces=[
                InterfaceDeclaration(
                    signature=item["signature"],
                    produces=item["produces"],
                    consumes=item["consumes"],
                    artifact=item.get("artifact", ""),
                )
                for item in model.interfaces
            ],
            handoff_log=list(model.handoff_log),
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    async def find_unit(self, contract_id: str, unit_id: str) -> Unit | None:
        """Devuelve una unidad del contrato o None."""
        stmt = select(ContractUnitModel).where(
            ContractUnitModel.contract_id == contract_id,
            ContractUnitModel.unit_id == unit_id,
        )
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        if model is None:
            return None
        artifacts = await self._load_artifacts(contract_id, unit_id)
        return self._model_to_unit(model, artifacts)

    async def reserve_artifact(self, contract_id: str, unit_id: str, path: str) -> bool:
        """Reserva el artefacto solo si sigue libre; False si otro se adelantó."""
        stmt = (
            update(ContractArtifactModel)
            .where(
                ContractArtifactModel.contract_id == contract_id,
                ContractArtifactModel.unit_id == unit_id,
                ContractArtifactModel.path == path,
                ContractArtifactModel.status == FREE_STATUS,
            )
            .values(status=RESERVED_STATUS)
        )
        result = await self._session.execute(stmt)
        return result.rowcount == 1

    async def deliver_unit(self, contract_id: str, unit_id: str, handoff_line: str) -> bool:
        """Entrega la unidad de forma atómica; False si no estaba lista."""
        artifacts = await self._load_artifacts(contract_id, unit_id)
        if not artifacts:
            return False
        if any(artifact.status.value != RESERVED_STATUS for artifact in artifacts):
            return False
        unit_model = await self._load_unit_model(contract_id, unit_id)
        if unit_model is None or unit_model.status == DELIVERED_UNIT_STATUS:
            return False
        await self._session.execute(
            update(ContractArtifactModel)
            .where(
                ContractArtifactModel.contract_id == contract_id,
                ContractArtifactModel.unit_id == unit_id,
            )
            .values(status=DELIVERED_STATUS)
        )
        await self._session.execute(
            update(ContractUnitModel)
            .where(
                ContractUnitModel.contract_id == contract_id,
                ContractUnitModel.unit_id == unit_id,
            )
            .values(status=DELIVERED_UNIT_STATUS)
        )
        contract_model = await self._load_contract_model(contract_id)
        if contract_model is None:
            return False
        log = list(contract_model.handoff_log)
        log.append(handoff_line)
        await self._session.execute(
            update(ContractModel)
            .where(ContractModel.id == contract_id)
            .values(handoff_log=log, updated_at=datetime.now(timezone.utc))
        )
        return True

    async def release_reserved_artifacts(self, contract_id: str) -> list[str]:
        """Devuelve a libre los artefactos reservados que quedaron colgados y lo registra."""
        contract = await self.find_by_id(contract_id)
        if contract is None:
            return []
        lines = contract.release_reserved_artifacts()
        if not lines:
            return []
        await self._session.execute(
            update(ContractArtifactModel)
            .where(
                ContractArtifactModel.contract_id == contract_id,
                ContractArtifactModel.status == RESERVED_STATUS,
            )
            .values(status=FREE_STATUS)
        )
        await self._session.execute(
            update(ContractModel)
            .where(ContractModel.id == contract_id)
            .values(
                handoff_log=list(contract.handoff_log),
                updated_at=datetime.now(timezone.utc),
            )
        )
        return lines

    async def list_units(self, contract_id: str, limit: int, offset: int) -> list[Unit]:
        """Lista las unidades del contrato en orden de declaración."""
        stmt = (
            select(ContractUnitModel)
            .where(ContractUnitModel.contract_id == contract_id)
            .order_by(ContractUnitModel.position)
            .limit(limit)
            .offset(offset)
        )
        result = await self._session.execute(stmt)
        units = []
        for model in result.scalars().all():
            artifacts = await self._load_artifacts(contract_id, model.unit_id)
            units.append(self._model_to_unit(model, artifacts))
        return units

    async def count_units(self, contract_id: str) -> int:
        """Cuenta las unidades del contrato."""
        stmt = (
            select(func.count())
            .select_from(ContractUnitModel)
            .where(ContractUnitModel.contract_id == contract_id)
        )
        result = await self._session.execute(stmt)
        return int(result.scalar_one())

    async def list_unit_titles(self, contract_ids: Sequence[str]) -> list[UnitTitleDTO]:
        """Devuelve el título de las unidades de esos contratos en UNA consulta."""
        stmt = (
            select(
                ContractUnitModel.contract_id,
                ContractUnitModel.unit_id,
                ContractUnitModel.title,
            )
            .where(ContractUnitModel.contract_id.in_(list(contract_ids)))
            .order_by(ContractUnitModel.contract_id, ContractUnitModel.position)
        )
        result = await self._session.execute(stmt)
        return [
            UnitTitleDTO(
                contract_id=row.contract_id,
                unit_id=row.unit_id,
                title=row.title,
            )
            for row in result
        ]

    async def _load_units(self, contract_id: str) -> list[Unit]:
        """Carga las unidades del contrato ordenadas por posición."""
        stmt = (
            select(ContractUnitModel)
            .where(ContractUnitModel.contract_id == contract_id)
            .order_by(ContractUnitModel.position)
        )
        result = await self._session.execute(stmt)
        units = []
        for model in result.scalars().all():
            artifacts = await self._load_artifacts(contract_id, model.unit_id)
            units.append(self._model_to_unit(model, artifacts))
        return units

    async def _load_artifacts(self, contract_id: str, unit_id: str) -> list[Artifact]:
        """Carga los artefactos de una unidad ordenados por ruta."""
        stmt = (
            select(ContractArtifactModel)
            .where(
                ContractArtifactModel.contract_id == contract_id,
                ContractArtifactModel.unit_id == unit_id,
            )
            .order_by(ContractArtifactModel.path)
        )
        result = await self._session.execute(stmt)
        return [
            Artifact(
                path=model.path,
                unit_id=model.unit_id,
                status=ArtifactStatus(model.status),
            )
            for model in result.scalars().all()
        ]

    async def _load_unit_model(
        self,
        contract_id: str,
        unit_id: str,
    ) -> ContractUnitModel | None:
        """Carga la fila de una unidad del contrato."""
        stmt = select(ContractUnitModel).where(
            ContractUnitModel.contract_id == contract_id,
            ContractUnitModel.unit_id == unit_id,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def _load_contract_model(self, contract_id: str) -> ContractModel | None:
        """Carga la fila del contrato."""
        stmt = select(ContractModel).where(ContractModel.id == contract_id)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    def _model_to_unit(model: ContractUnitModel, artifacts: list[Artifact]) -> Unit:
        """Convierte la fila de unidad en entidad de dominio."""
        return Unit(
            id=model.unit_id,
            title=model.title,
            agent_id=model.agent_id,
            artifacts=artifacts,
            depends_on=list(model.depends_on),
            criterion=model.criterion,
            status=UnitStatus(model.status),
        )
