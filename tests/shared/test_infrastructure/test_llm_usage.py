"""Tests del ayudante compartido que lee o estima el uso de tokens."""
import ast
import math
from pathlib import Path

import pytest

from coetus.shared.domain.token_usage import TokenUsage
from coetus.shared.infrastructure.llm_usage import (
    CONSERVATIVE_CHARS_PER_TOKEN,
    estimated_usage,
    provider_usage,
)

MODULE = (
    Path(__file__).resolve().parents[3]
    / "src"
    / "coetus"
    / "shared"
    / "infrastructure"
    / "llm_usage.py"
)


class TestProviderUsage:
    def test_reads_the_tokens_of_the_usage_block(self) -> None:
        """Lee los tokens de entrada y de salida del bloque `usage` del proveedor."""
        data = {
            "choices": [{"message": {"content": "hola"}}],
            "usage": {"prompt_tokens": 1200, "completion_tokens": 300},
        }

        assert provider_usage(data) == TokenUsage(input_tokens=1200, output_tokens=300)

    def test_ignores_the_other_keys_of_the_block(self) -> None:
        """Otras claves del bloque (el total del proveedor) no se tienen en cuenta."""
        data = {"usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}

        assert provider_usage(data) == TokenUsage(input_tokens=10, output_tokens=5)

    def test_returns_none_without_the_block(self) -> None:
        """Sin bloque `usage` no hay uso que reportar."""
        assert provider_usage({"choices": []}) is None
        assert provider_usage({}) is None

    @pytest.mark.parametrize("block", ["muchos tokens", 12, [], None])
    def test_returns_none_when_the_block_is_not_an_object(self, block: object) -> None:
        """Un bloque que no es un objeto no se puede leer."""
        assert provider_usage({"usage": block}) is None

    @pytest.mark.parametrize(
        "block",
        [
            {"prompt_tokens": "1200", "completion_tokens": 300},
            {"prompt_tokens": 1200},
            {"completion_tokens": 300},
            {"prompt_tokens": -1, "completion_tokens": 300},
            {"prompt_tokens": 1200, "completion_tokens": -1},
            {"prompt_tokens": 1.5, "completion_tokens": 300},
            {"prompt_tokens": None, "completion_tokens": 300},
            {"prompt_tokens": True, "completion_tokens": 300},
        ],
    )
    def test_returns_none_when_a_value_is_not_a_non_negative_integer(
        self,
        block: dict,
    ) -> None:
        """Un valor que no es un entero no negativo hace que el adaptador estime."""
        assert provider_usage({"usage": block}) is None

    def test_accepts_a_zero_usage(self) -> None:
        """Cero es un entero no negativo válido: el proveedor puede reportar uso nulo."""
        assert provider_usage({"usage": {"prompt_tokens": 0, "completion_tokens": 0}}) == (
            TokenUsage.zero()
        )


class TestEstimatedUsage:
    @pytest.mark.parametrize(
        ("size", "tokens"),
        [(0, 0), (1, 1), (3, 1), (4, 2), (300, 100)],
    )
    def test_estimates_the_least_integer_not_below_the_characters_over_three(
        self,
        size: int,
        tokens: int,
    ) -> None:
        """La estimación es el menor entero que no baja de los caracteres entre tres."""
        assert estimated_usage("a" * size, "") == TokenUsage(input_tokens=tokens, output_tokens=0)

    def test_estimates_the_prompt_and_the_response_separately(self) -> None:
        """Cada lado se estima por su cuenta: el prompt y la respuesta no se mezclan."""
        usage = estimated_usage("a" * 300, "b" * 4)

        assert usage == TokenUsage(input_tokens=100, output_tokens=2)
        assert usage.total == 102

    def test_estimates_zero_for_an_empty_text(self) -> None:
        """Un texto vacío estima cero tokens."""
        assert estimated_usage("", "") == TokenUsage.zero()

    def test_uses_the_conservative_ratio(self) -> None:
        """El ratio conservador declarado es de 3 caracteres por token (sobreestima)."""
        assert CONSERVATIVE_CHARS_PER_TOKEN == 3
        assert estimated_usage("a" * 301, "").input_tokens == math.ceil(301 / 3)


class TestLlmUsageIsPure:
    def test_the_module_imports_no_network_no_framework_and_no_logging(self) -> None:
        """Es un ayudante puro: no sale a la red, no usa frameworks ni logger."""
        tree = ast.parse(MODULE.read_text(encoding="utf-8"))
        imported: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.append(node.module)

        forbidden = ("httpx", "requests", "aiohttp", "sqlalchemy", "structlog", "logging")
        assert [name for name in imported if name.split(".")[0] in forbidden] == []
