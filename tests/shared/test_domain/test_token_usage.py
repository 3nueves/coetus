"""Tests del value object compartido del uso de tokens."""
import ast
import dataclasses
from pathlib import Path
from typing import get_type_hints

import pytest

from coetus.execution.domain.value_objects.unit_attempt import UnitAttempt
from coetus.shared.domain.exceptions import ValidationError
from coetus.shared.domain.token_usage import TokenUsage
from coetus.tasks.application.dtos.classified_task import ClassifiedTask

MODULE = (
    Path(__file__).resolve().parents[3]
    / "src"
    / "coetus"
    / "shared"
    / "domain"
    / "token_usage.py"
)
FORBIDDEN_IMPORTS = ("sqlalchemy", "fastapi", "httpx", "structlog", "logging", "pydantic")


def _imports(path: Path) -> list[str]:
    """Módulos importados por un fichero."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    return names


class TestTokenUsage:
    def test_sums_two_usages_and_reports_its_total(self) -> None:
        """Dos usos se suman lado a lado y el total es la suma de los dos."""
        first = TokenUsage(input_tokens=1200, output_tokens=300)
        second = TokenUsage(input_tokens=100, output_tokens=50)

        total = first + second

        assert total == TokenUsage(input_tokens=1300, output_tokens=350)
        assert total.total == 1650
        assert first.total == 1500

    def test_zero_is_the_neutral_of_the_sum(self) -> None:
        """`zero()` es el punto de partida: no cambia el uso al sumarlo."""
        usage = TokenUsage(input_tokens=10, output_tokens=5)

        assert TokenUsage.zero().total == 0
        assert TokenUsage.zero() + usage == usage
        assert usage + TokenUsage.zero() == usage

    def test_rejects_a_negative_count(self) -> None:
        """Un uso negativo no se admite, ni en la entrada ni en la salida."""
        with pytest.raises(ValidationError):
            TokenUsage(input_tokens=-1, output_tokens=0)

        with pytest.raises(ValidationError):
            TokenUsage(input_tokens=0, output_tokens=-1)

    def test_is_immutable(self) -> None:
        """El uso de una llamada se registra una vez y no se retoca."""
        usage = TokenUsage(input_tokens=1, output_tokens=2)

        with pytest.raises(dataclasses.FrozenInstanceError):
            usage.input_tokens = 5

    def test_the_module_is_pure(self) -> None:
        """El value object no importa frameworks, drivers ni logging."""
        offenders = [
            name
            for name in _imports(MODULE)
            if name.split(".")[0] in FORBIDDEN_IMPORTS
        ]

        assert offenders == []
        assert "print(" not in MODULE.read_text(encoding="utf-8")


class TestTokenUsageIsTheSharedVocabulary:
    def test_it_is_the_type_of_the_usage_of_a_classified_task(self) -> None:
        """El uso del clasificador (`tasks`) es este mismo value object."""
        assert get_type_hints(ClassifiedTask)["usage"] is TokenUsage

    def test_it_is_the_type_of_the_usage_of_a_unit_attempt(self) -> None:
        """El uso del intento de una unidad (`execution`) es este mismo value object."""
        assert get_type_hints(UnitAttempt)["usage"] is TokenUsage

    def test_the_default_of_both_fields_is_the_neutral(self) -> None:
        """Los dos campos arrancan en uso cero: las construcciones previas siguen valiendo."""
        assert ClassifiedTask(
            title="t",
            hard="astronaut",
            medium="planner",
            soft="symbolist",
            criticity="must",
            confidence=0.9,
        ).usage == TokenUsage.zero()
        assert UnitAttempt(
            level="original",
            agent_id="a1",
            passed=False,
            reason="el criterio de la unidad falló",
            criterion_log="1 failed",
        ).usage == TokenUsage.zero()
