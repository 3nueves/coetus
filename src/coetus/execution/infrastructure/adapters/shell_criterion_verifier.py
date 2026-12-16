"""Adaptador del criterio: ejecuta el comando de la unidad y decide por su salida."""
import asyncio
from pathlib import Path

from coetus.execution.application.dtos.criterion_result_dto import CriterionResultDTO
from coetus.execution.application.interfaces.criterion_verifier import CriterionVerifier
from coetus.execution.domain.entities.unit_outcome import CRITERION_TIMEOUT_LOG
from coetus.shared.infrastructure.logger import get_logger

logger = get_logger(__name__)

DEFAULT_CRITERION_TIMEOUT_SECONDS = 120
DEFAULT_CRITERION_MAX_LOG_CHARS = 8000
TIMEOUT_EXIT_CODE = -1
TRUNCATION_MARK = "...[salida truncada"


class ShellCriterionVerifier(CriterionVerifier):
    """Ejecuta el criterio como comando en el workspace y nunca lanza."""

    def __init__(
        self,
        workspace_root: str,
        timeout_seconds: int = DEFAULT_CRITERION_TIMEOUT_SECONDS,
        max_log_chars: int = DEFAULT_CRITERION_MAX_LOG_CHARS,
    ) -> None:
        self._workspace_root = workspace_root
        self._timeout_seconds = timeout_seconds
        self._max_log_chars = max_log_chars

    async def verify(self, workspace: str, criterion: str) -> CriterionResultDTO:
        """Ejecuta el criterio y traduce el resultado a un DTO, sin propagar errores."""
        cwd = Path(self._workspace_root) / workspace
        try:
            process = await asyncio.create_subprocess_shell(
                criterion,
                cwd=cwd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except OSError as exc:
            return self._failed_to_run(workspace, exc)
        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=self._timeout_seconds,
            )
        except asyncio.TimeoutError:
            process.kill()
            await process.wait()
            logger.warning("criterion_timed_out", workspace=workspace)
            return CriterionResultDTO(
                passed=False,
                exit_code=TIMEOUT_EXIT_CODE,
                log=CRITERION_TIMEOUT_LOG,
            )
        except OSError as exc:
            return self._failed_to_run(workspace, exc)
        returncode = process.returncode if process.returncode is not None else TIMEOUT_EXIT_CODE
        return self._result(returncode, stdout, stderr, self._max_log_chars)

    def _failed_to_run(self, workspace: str, exc: OSError) -> CriterionResultDTO:
        """Traduce un comando que no llegó a ejecutarse en un resultado fallido."""
        logger.warning("criterion_not_executed", workspace=workspace, error=str(exc))
        return CriterionResultDTO(passed=False, exit_code=TIMEOUT_EXIT_CODE, log=str(exc))

    @classmethod
    def _result(
        cls,
        returncode: int,
        stdout: bytes,
        stderr: bytes,
        max_log_chars: int,
    ) -> CriterionResultDTO:
        """Decide por el código de salida y compone el log del comando, ya acotado."""
        output = (stdout + stderr).decode("utf-8", errors="replace").strip()
        log = output or f"el criterio salió con código {returncode}"
        return CriterionResultDTO(
            passed=returncode == 0,
            exit_code=returncode,
            log=_truncated(log, max_log_chars),
        )


def _truncated(text: str, max_chars: int) -> str:
    """Recorta el log registrado para que la salida de un criterio no crezca sin control."""
    if max_chars <= 0 or len(text) <= max_chars:
        return text
    return (
        f"{text[:max_chars]}\n"
        f"{TRUNCATION_MARK}: {len(text)} caracteres, se registran {max_chars}]"
    )
