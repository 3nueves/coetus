"""Tests del adaptador del criterio: el único test de la suite que lanza procesos."""
import sys
from pathlib import Path

from coetus.execution.domain.entities.unit_outcome import CRITERION_TIMEOUT_LOG
from coetus.execution.infrastructure.adapters.shell_criterion_verifier import (
    DEFAULT_CRITERION_MAX_LOG_CHARS,
    TRUNCATION_MARK,
    ShellCriterionVerifier,
)

WORKSPACE = "demo"


def _verifier(
    tmp_path: Path,
    timeout_seconds: int = 10,
    max_log_chars: int = DEFAULT_CRITERION_MAX_LOG_CHARS,
) -> ShellCriterionVerifier:
    """Adaptador con su workspace ya creado dentro de un directorio temporal."""
    (tmp_path / WORKSPACE).mkdir(parents=True, exist_ok=True)
    return ShellCriterionVerifier(
        workspace_root=str(tmp_path),
        timeout_seconds=timeout_seconds,
        max_log_chars=max_log_chars,
    )


def _python(code: str) -> str:
    """Comando trivial de Python, sin depender del PATH."""
    return f'"{sys.executable}" -c "{code}"'


class TestShellCriterionVerifier:
    async def test_a_command_that_exits_zero_passes(self, tmp_path: Path) -> None:
        """Un comando con salida 0 pasa y deja su salida en el log."""
        result = await _verifier(tmp_path).verify(WORKSPACE, _python("print('todo verde')"))

        assert result.passed is True
        assert result.exit_code == 0
        assert result.log == "todo verde"

    async def test_a_command_that_fails_carries_its_code_and_its_output(
        self,
        tmp_path: Path,
    ) -> None:
        """Un comando con salida distinta de 0 falla y deja su código y su salida."""
        result = await _verifier(tmp_path).verify(
            WORKSPACE,
            _python("import sys; print('boom'); sys.exit(1)"),
        )

        assert result.passed is False
        assert result.exit_code == 1
        assert "boom" in result.log

    async def test_the_log_also_carries_what_the_command_wrote_to_stderr(
        self,
        tmp_path: Path,
    ) -> None:
        """La salida de error también forma parte del log."""
        result = await _verifier(tmp_path).verify(
            WORKSPACE,
            _python("import sys; sys.stderr.write('error\\n')"),
        )

        assert result.passed is True
        assert "error" in result.log

    async def test_a_silent_failure_logs_the_exit_code(self, tmp_path: Path) -> None:
        """Un comando que no imprime nada deja su código de salida en el log."""
        result = await _verifier(tmp_path).verify(WORKSPACE, _python("import sys; sys.exit(3)"))

        assert result.passed is False
        assert result.exit_code == 3
        assert result.log == "el criterio salió con código 3"

    async def test_the_command_runs_inside_the_workspace(self, tmp_path: Path) -> None:
        """El criterio se ejecuta con el workspace como directorio de trabajo."""
        verifier = _verifier(tmp_path)
        (tmp_path / WORKSPACE / "marca.txt").write_text("dentro", encoding="utf-8")

        result = await verifier.verify(
            WORKSPACE,
            _python("print(open('marca.txt').read())"),
        )

        assert result.passed is True
        assert result.log == "dentro"

    async def test_a_command_that_exceeds_the_time_limit_fails(self, tmp_path: Path) -> None:
        """Un comando que agota el tiempo límite falla y lo deja escrito."""
        result = await _verifier(tmp_path, timeout_seconds=1).verify(
            WORKSPACE,
            _python("import time; time.sleep(30)"),
        )

        assert result.passed is False
        assert result.log == CRITERION_TIMEOUT_LOG

    async def test_an_unknown_command_does_not_raise(self, tmp_path: Path) -> None:
        """Un comando que no existe es un resultado fallido con su log, no una excepción."""
        result = await _verifier(tmp_path).verify(WORKSPACE, "comando-que-no-existe --ahora")

        assert result.passed is False
        assert result.log != ""

    async def test_a_missing_workspace_does_not_raise(self, tmp_path: Path) -> None:
        """Un workspace que no existe es un resultado fallido con su log."""
        verifier = ShellCriterionVerifier(workspace_root=str(tmp_path), timeout_seconds=10)

        result = await verifier.verify("no-existe", _python("print('nunca')"))

        assert result.passed is False
        assert result.log != ""


class TestShellCriterionVerifierLogLimit:
    async def test_an_output_above_the_limit_is_truncated_with_its_mark(
        self,
        tmp_path: Path,
    ) -> None:
        """Una salida por encima del límite se recorta y el log dice cuánto se registró."""
        result = await _verifier(tmp_path, max_log_chars=100).verify(
            WORKSPACE,
            _python("print('x' * 50000)"),
        )

        assert result.passed is True
        assert result.exit_code == 0
        assert result.log.startswith("x" * 100)
        assert TRUNCATION_MARK in result.log
        assert "50000" in result.log
        assert "100" in result.log
        assert len(result.log) < 200

    async def test_an_output_below_the_limit_is_logged_whole_and_without_the_mark(
        self,
        tmp_path: Path,
    ) -> None:
        """Una salida por debajo del límite se registra entera y sin ninguna marca."""
        result = await _verifier(tmp_path, max_log_chars=100).verify(
            WORKSPACE,
            _python("print('corto')"),
        )

        assert result.log == "corto"
        assert TRUNCATION_MARK not in result.log

    async def test_a_limit_of_zero_does_not_truncate(self, tmp_path: Path) -> None:
        """Un límite de 0 significa sin límite: la salida entera se registra."""
        result = await _verifier(tmp_path, max_log_chars=0).verify(
            WORKSPACE,
            _python("print('x' * 50000)"),
        )

        assert result.log == "x" * 50000
        assert TRUNCATION_MARK not in result.log

    async def test_the_truncation_also_applies_to_the_synthetic_log(self, tmp_path: Path) -> None:
        """El log sintético de un comando mudo tampoco crece sin control."""
        result = await _verifier(tmp_path, max_log_chars=5).verify(
            WORKSPACE,
            _python("import sys; sys.exit(3)"),
        )

        assert result.exit_code == 3
        assert result.log.startswith("el cr")
        assert TRUNCATION_MARK in result.log
