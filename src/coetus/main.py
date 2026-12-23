"""Composition Root: crea la app FastAPI y cablea las dependencias."""
from collections.abc import Awaitable, Callable

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from coetus.agents.infrastructure.presentation.exception_handlers import (
    register_exception_handlers as register_agents_exception_handlers,
)
from coetus.agents.infrastructure.presentation.routes import router as agents_router
from coetus.config.settings import Settings, settings
from coetus.execution.application.commands.deliver_unit import DeliverUnit
from coetus.execution.application.commands.reserve_artifact import ReserveArtifact
from coetus.execution.application.tasks.run_execution import RunExecution
from coetus.execution.domain.services.criterion_policy import parse_allowed_commands
from coetus.execution.infrastructure.adapters.agent_catalog_adapter import AgentCatalogAdapter
from coetus.execution.infrastructure.adapters.llm_agent_runner import LlmAgentRunner
from coetus.execution.infrastructure.adapters.llm_contract_drafter import LlmContractDrafter
from coetus.execution.infrastructure.adapters.shell_criterion_verifier import (
    ShellCriterionVerifier,
)
from coetus.execution.infrastructure.adapters.task_read_adapter import TaskReadAdapter
from coetus.execution.infrastructure.presentation.exception_handlers import (
    register_exception_handlers as register_execution_exception_handlers,
)
from coetus.execution.infrastructure.presentation.routes import router as contracts_router
from coetus.execution.infrastructure.presentation.routes_executions import (
    router as executions_router,
)
from coetus.execution.infrastructure.presentation.routes_tablero import (
    router as tablero_router,
)
from coetus.execution.infrastructure.repositories.contract_repository import (
    SQLAlchemyContractRepository,
)
from coetus.execution.infrastructure.repositories.execution_repository import (
    SQLAlchemyExecutionRepository,
)
from coetus.shared.application.interfaces.event_bus import EventBus
from coetus.shared.infrastructure.database import create_engine, create_session_factory
from coetus.shared.infrastructure.event_bus import InMemoryEventBus
from coetus.shared.infrastructure.logger import configure_logging, get_logger
from coetus.tasks.infrastructure.adapters.llm_task_classifier import LlmTaskClassifier
from coetus.tasks.infrastructure.presentation.exception_handlers import (
    register_exception_handlers as register_tasks_exception_handlers,
)
from coetus.tasks.infrastructure.presentation.routes import router as tasks_router
from coetus.teams.infrastructure.presentation.exception_handlers import (
    register_exception_handlers as register_teams_exception_handlers,
)
from coetus.teams.infrastructure.presentation.routes import router as teams_router

logger = get_logger(__name__)


def _build_run_execution_fn(
    session_factory: async_sessionmaker[AsyncSession],
    event_bus: EventBus,
    settings: Settings,
) -> Callable[[str], Awaitable[None]]:
    """Construye la tarea de fondo que ejecuta un contrato: crea su propia sesión."""

    async def run_execution(execution_id: str) -> None:
        async with session_factory() as session:
            contract_repository = SQLAlchemyContractRepository(session)
            task = RunExecution(
                contract_repository=contract_repository,
                execution_repository=SQLAlchemyExecutionRepository(session),
                reserve_artifact=ReserveArtifact(
                    contract_repository=contract_repository,
                    event_bus=event_bus,
                ),
                deliver_unit=DeliverUnit(
                    contract_repository=contract_repository,
                    event_bus=event_bus,
                ),
                agent_runner=LlmAgentRunner(
                    base_url=settings.llm_base_url,
                    api_key=settings.llm_api_key,
                    model=settings.llm_model,
                    workspace_root=settings.execution_workspace_root,
                    timeout_seconds=settings.llm_timeout_seconds,
                    response_format=settings.llm_response_format,
                ),
                criterion_verifier=ShellCriterionVerifier(
                    workspace_root=settings.execution_workspace_root,
                    timeout_seconds=settings.execution_criterion_timeout_seconds,
                    max_log_chars=settings.execution_criterion_max_log_chars,
                ),
                event_bus=event_bus,
                commit_fn=session.commit,
                task_reader=TaskReadAdapter(session),
                agent_catalog=AgentCatalogAdapter(session),
                repair_budget=settings.execution_repair_budget,
                repair_global_budget=settings.execution_repair_global_budget,
                max_tokens=settings.execution_max_tokens,
                allowed_commands=parse_allowed_commands(settings.criterion_allowed_commands),
            )
            try:
                await task.execute(execution_id)
            except Exception:
                logger.error("run_execution_failed", execution_id=execution_id, exc_info=True)

    return run_execution


def create_app() -> FastAPI:
    """Construye la aplicación y su grafo de dependencias."""
    configure_logging(settings.log_level)

    app = FastAPI(title="Coetus", version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.engine = create_engine(settings.db_url)
    app.state.session_factory = create_session_factory(app.state.engine)
    app.state.event_bus = InMemoryEventBus()
    app.state.task_classifier = LlmTaskClassifier(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        timeout_seconds=settings.llm_timeout_seconds,
        response_format=settings.llm_response_format,
    )
    app.state.confidence_threshold = settings.classifier_confidence_threshold
    app.state.api_key = settings.api_key
    app.state.price_per_million_tokens = settings.llm_price_per_million_tokens
    app.state.contract_drafter = LlmContractDrafter(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        timeout_seconds=settings.llm_timeout_seconds,
        response_format=settings.llm_response_format,
    )
    app.state.run_execution_fn = _build_run_execution_fn(
        app.state.session_factory,
        app.state.event_bus,
        settings,
    )

    register_agents_exception_handlers(app)
    register_tasks_exception_handlers(app)
    register_teams_exception_handlers(app)
    register_execution_exception_handlers(app)

    app.include_router(agents_router)
    app.include_router(tasks_router)
    app.include_router(teams_router)
    app.include_router(contracts_router)
    app.include_router(executions_router)
    app.include_router(tablero_router)

    @app.get("/healthz", tags=["health"])
    async def healthz() -> dict[str, str]:
        """Health check para Docker y monitorización."""
        return {"status": "ok"}

    @app.get("/", tags=["health"])
    async def root() -> dict[str, str]:
        """Identifica el servicio."""
        return {"service": "coetus", "status": "running"}

    return app


app = create_app()
