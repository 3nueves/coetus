"""Repositorio SQLAlchemy de la ejecución y sus resultados por unidad."""
from datetime import datetime
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from coetus.execution.application.interfaces.execution_repository import ExecutionRepository
from coetus.execution.domain.entities.execution import Execution
from coetus.execution.domain.entities.unit_outcome import UnitOutcome
from coetus.execution.domain.value_objects.execution_status import (
    PENDING_EXECUTION_STATUS,
    RUNNING_EXECUTION_STATUS,
    ExecutionStatus,
)
from coetus.execution.domain.value_objects.outcome_status import OutcomeStatus
from coetus.execution.domain.value_objects.unit_attempt import UnitAttempt
from coetus.execution.domain.value_objects.workspace_path import WorkspacePath
from coetus.execution.infrastructure.persistence.models import (
    ExecutionModel,
    ExecutionOutcomeModel,
)
from coetus.shared.domain.token_usage import TokenUsage


class SQLAlchemyExecutionRepository(ExecutionRepository):
    """Guarda y recupera ejecuciones y aplica sus transiciones guardadas."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, execution: Execution) -> None:
        """Inserta la ejecución y los resultados que ya tuviera."""
        self._session.add(
            ExecutionModel(
                id=execution.id,
                contract_id=execution.contract_id,
                workspace=execution.workspace.value,
                status=execution.status.value,
                unit_ids=list(execution.unit_ids),
                tokens_spent=self._usage_dict(execution.tokens_spent),
                created_at=execution.created_at,
                updated_at=execution.updated_at,
                finished_at=execution.finished_at,
            )
        )
        for position, outcome in enumerate(execution.outcomes):
            self._session.add(self._outcome_model(execution.id, outcome, position))
        await self._session.flush()

    async def find_by_id(self, execution_id: str) -> Execution | None:
        """Reconstruye el agregado completo de la ejecución."""
        stmt = select(ExecutionModel).where(ExecutionModel.id == execution_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        if model is None:
            return None
        outcomes = await self._load_outcomes(execution_id)
        return self._model_to_entity(model, outcomes)

    async def mark_running(self, execution_id: str, started_at: datetime) -> bool:
        """Pasa la ejecución a en curso solo si seguía pendiente."""
        stmt = (
            update(ExecutionModel)
            .where(
                ExecutionModel.id == execution_id,
                ExecutionModel.status == PENDING_EXECUTION_STATUS,
            )
            .values(status=RUNNING_EXECUTION_STATUS, updated_at=started_at)
        )
        result = await self._session.execute(stmt)
        return result.rowcount == 1

    async def record_outcome(
        self,
        execution_id: str,
        outcome: UnitOutcome,
        position: int,
    ) -> None:
        """Inserta el resultado de una unidad del plan."""
        self._session.add(self._outcome_model(execution_id, outcome, position))
        await self._session.flush()

    async def record_usage(self, execution_id: str, tokens_spent: TokenUsage) -> None:
        """Actualiza el gasto acumulado de la ejecución."""
        stmt = (
            update(ExecutionModel)
            .where(ExecutionModel.id == execution_id)
            .values(tokens_spent=self._usage_dict(tokens_spent))
        )
        await self._session.execute(stmt)

    async def finish(self, execution_id: str, status: str, finished_at: datetime) -> bool:
        """Cierra la ejecución solo si seguía en curso."""
        stmt = (
            update(ExecutionModel)
            .where(
                ExecutionModel.id == execution_id,
                ExecutionModel.status == RUNNING_EXECUTION_STATUS,
            )
            .values(status=status, finished_at=finished_at, updated_at=finished_at)
        )
        result = await self._session.execute(stmt)
        return result.rowcount == 1

    async def find_recent(self, limit: int) -> list[Execution]:
        """Devuelve las ejecuciones más recientes, con su plan y sus resultados."""
        stmt = (
            select(ExecutionModel)
            .order_by(ExecutionModel.created_at.desc(), ExecutionModel.id.desc())
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        executions = []
        for model in result.scalars().all():
            outcomes = await self._load_outcomes(model.id)
            executions.append(self._model_to_entity(model, outcomes))
        return executions

    async def _load_outcomes(self, execution_id: str) -> list[UnitOutcome]:
        """Carga los resultados de la ejecución ordenados por posición."""
        stmt = (
            select(ExecutionOutcomeModel)
            .where(ExecutionOutcomeModel.execution_id == execution_id)
            .order_by(ExecutionOutcomeModel.position)
        )
        result = await self._session.execute(stmt)
        return [
            UnitOutcome(
                unit_id=model.unit_id,
                status=OutcomeStatus(model.status),
                reason=model.reason,
                criterion_log=model.criterion_log,
                attempts=[
                    UnitAttempt(
                        level=attempt["level"],
                        agent_id=attempt["agent_id"],
                        passed=attempt["passed"],
                        reason=attempt["reason"],
                        criterion_log=attempt["criterion_log"],
                        usage=self._usage_from_dict(attempt.get("usage", {})),
                    )
                    for attempt in model.attempts
                ],
            )
            for model in result.scalars().all()
        ]

    @staticmethod
    def _outcome_model(
        execution_id: str,
        outcome: UnitOutcome,
        position: int,
    ) -> ExecutionOutcomeModel:
        """Convierte el resultado de dominio en fila, con sus intentos."""
        return ExecutionOutcomeModel(
            id=str(uuid4()),
            execution_id=execution_id,
            unit_id=outcome.unit_id,
            status=outcome.status.value,
            reason=outcome.reason,
            criterion_log=outcome.criterion_log,
            attempts=[
                {
                    "level": attempt.level,
                    "agent_id": attempt.agent_id,
                    "passed": attempt.passed,
                    "reason": attempt.reason,
                    "criterion_log": attempt.criterion_log,
                    "usage": SQLAlchemyExecutionRepository._usage_dict(attempt.usage),
                }
                for attempt in outcome.attempts
            ],
            position=position,
        )

    @staticmethod
    def _usage_dict(usage: TokenUsage) -> dict:
        """Serializa el uso de tokens de una llamada para su columna JSON."""
        return {"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens}

    @staticmethod
    def _usage_from_dict(data: dict | None) -> TokenUsage:
        """Reconstruye el uso de tokens; sin la clave (fila anterior) es uso cero."""
        if not data:
            return TokenUsage.zero()
        return TokenUsage(
            input_tokens=int(data.get("input_tokens", 0)),
            output_tokens=int(data.get("output_tokens", 0)),
        )

    @staticmethod
    def _model_to_entity(model: ExecutionModel, outcomes: list[UnitOutcome]) -> Execution:
        """Convierte la fila de ejecución en entidad de dominio."""
        return Execution(
            id=model.id,
            contract_id=model.contract_id,
            workspace=WorkspacePath(model.workspace),
            status=ExecutionStatus(model.status),
            unit_ids=list(model.unit_ids),
            outcomes=outcomes,
            created_at=model.created_at,
            updated_at=model.updated_at,
            finished_at=model.finished_at,
            tokens_spent=SQLAlchemyExecutionRepository._usage_from_dict(model.tokens_spent),
        )
