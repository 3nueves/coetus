"""Mapeo de excepciones del módulo tasks a respuestas HTTP."""
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from coetus.shared.infrastructure.logger import get_logger
from coetus.tasks.application.exceptions import ClassifierUnavailableError
from coetus.tasks.domain.exceptions.task import (
    EmptyTaskTextError,
    InvalidCriticityError,
    TaskNotFoundError,
)

logger = get_logger(__name__)


def register_exception_handlers(app: FastAPI) -> None:
    """Registra los handlers de excepciones del módulo tasks."""

    @app.exception_handler(TaskNotFoundError)
    async def _task_not_found(request: Request, exc: TaskNotFoundError) -> JSONResponse:
        """Devuelve 404 cuando la tarea no existe."""
        logger.info("task_not_found", error=str(exc))
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": str(exc)},
        )

    @app.exception_handler(EmptyTaskTextError)
    async def _empty_task_text(request: Request, exc: EmptyTaskTextError) -> JSONResponse:
        """Devuelve 422 cuando el texto de la tarea está vacío."""
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": str(exc)},
        )

    @app.exception_handler(InvalidCriticityError)
    async def _invalid_criticity(request: Request, exc: InvalidCriticityError) -> JSONResponse:
        """Devuelve 422 cuando la criticidad está fuera del catálogo."""
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": str(exc)},
        )

    @app.exception_handler(ClassifierUnavailableError)
    async def _classifier_unavailable(
        request: Request,
        exc: ClassifierUnavailableError,
    ) -> JSONResponse:
        """Devuelve 502 cuando el clasificador no responde o devuelve basura."""
        logger.error("classifier_unavailable", error=str(exc))
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"detail": "el clasificador no está disponible"},
        )
