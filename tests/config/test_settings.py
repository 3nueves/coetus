"""Tests de la configuración del clasificador leída del entorno."""
from pathlib import Path

import pytest

from coetus.config.settings import Settings

ENV_EXAMPLE = Path(__file__).resolve().parents[2] / ".env.example"


class TestLlmResponseFormat:
    def test_reads_the_response_format_from_the_environment(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """La variable LLM_RESPONSE_FORMAT define el formato de respuesta."""
        monkeypatch.setenv("LLM_RESPONSE_FORMAT", "json_object")

        assert Settings(_env_file=None).llm_response_format == "json_object"

    def test_defaults_to_json_schema_without_the_variable(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Sin la variable, el formato por defecto es json_schema."""
        monkeypatch.delenv("LLM_RESPONSE_FORMAT", raising=False)

        assert Settings(_env_file=None).llm_response_format == "json_schema"

    def test_env_example_declares_json_schema(self) -> None:
        """`.env.example` documenta el valor por defecto del formato."""
        assert "LLM_RESPONSE_FORMAT=json_schema" in ENV_EXAMPLE.read_text(encoding="utf-8")


class TestExecutionMaxTokens:
    def test_reads_the_ceiling_from_the_environment(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """La variable EXECUTION_MAX_TOKENS define el techo de una ejecución."""
        monkeypatch.setenv("EXECUTION_MAX_TOKENS", "1234")

        assert Settings(_env_file=None).execution_max_tokens == 1234

    def test_defaults_to_a_generous_ceiling(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Sin la variable, el techo por defecto es 200000 tokens."""
        monkeypatch.delenv("EXECUTION_MAX_TOKENS", raising=False)

        assert Settings(_env_file=None).execution_max_tokens == 200000


class TestLlmPricePerMillionTokens:
    def test_reads_the_price_from_the_environment(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """La variable LLM_PRICE_PER_MILLION_TOKENS define el precio del millón de tokens."""
        monkeypatch.setenv("LLM_PRICE_PER_MILLION_TOKENS", "2.5")

        assert Settings(_env_file=None).llm_price_per_million_tokens == 2.5

    def test_defaults_to_no_price(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Sin la variable no hay precio: la respuesta no informará de coste."""
        monkeypatch.delenv("LLM_PRICE_PER_MILLION_TOKENS", raising=False)

        assert Settings(_env_file=None).llm_price_per_million_tokens == 0


class TestBudgetEnvExample:
    def test_env_example_declares_the_ceiling_and_the_price(self) -> None:
        """`.env.example` documenta el techo y el precio del presupuesto."""
        text = ENV_EXAMPLE.read_text(encoding="utf-8")

        assert "EXECUTION_MAX_TOKENS=200000" in text
        assert "LLM_PRICE_PER_MILLION_TOKENS=0" in text


class TestCriterionAllowedCommands:
    def test_reads_the_white_list_from_the_environment(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """La variable CRITERION_ALLOWED_COMMANDS define la lista blanca de intérpretes."""
        monkeypatch.setenv("CRITERION_ALLOWED_COMMANDS", "python,pytest")

        assert Settings(_env_file=None).criterion_allowed_commands == "python,pytest"

    def test_defaults_to_the_sensible_list(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Sin la variable, la lista blanca por defecto es la de los intérpretes sensatos."""
        monkeypatch.delenv("CRITERION_ALLOWED_COMMANDS", raising=False)

        assert (
            Settings(_env_file=None).criterion_allowed_commands
            == "python,python3,pytest,node,npm test,make"
        )

    def test_env_example_declares_the_white_list(self) -> None:
        """`.env.example` documenta la lista blanca y su valor por defecto."""
        text = ENV_EXAMPLE.read_text(encoding="utf-8")

        assert "CRITERION_ALLOWED_COMMANDS=python,python3,pytest,node,npm test,make" in text


class TestExecutionCriterionMaxLogChars:
    def test_reads_the_log_limit_from_the_environment(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """La variable EXECUTION_CRITERION_MAX_LOG_CHARS define el límite del log del criterio."""
        monkeypatch.setenv("EXECUTION_CRITERION_MAX_LOG_CHARS", "123")

        assert Settings(_env_file=None).execution_criterion_max_log_chars == 123

    def test_defaults_to_a_bounded_log(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Sin la variable, el límite por defecto del log es 8000 caracteres."""
        monkeypatch.delenv("EXECUTION_CRITERION_MAX_LOG_CHARS", raising=False)

        assert Settings(_env_file=None).execution_criterion_max_log_chars == 8000

    def test_env_example_declares_the_log_limit(self) -> None:
        """`.env.example` documenta el límite del log del criterio y su valor por defecto."""
        text = ENV_EXAMPLE.read_text(encoding="utf-8")

        assert "EXECUTION_CRITERION_MAX_LOG_CHARS=8000" in text


class TestApiKey:
    def test_reads_the_api_key_from_the_environment(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """La variable API_KEY define la clave que exigen los endpoints que mutan."""
        monkeypatch.setenv("API_KEY", "secreta-123")

        assert Settings(_env_file=None).api_key == "secreta-123"

    def test_defaults_to_no_api_key(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Sin la variable no hay clave: la API funciona como el uso local de hoy."""
        monkeypatch.delenv("API_KEY", raising=False)

        assert Settings(_env_file=None).api_key == ""

    def test_env_example_documents_the_api_key(self) -> None:
        """`.env.example` declara la clave y explica qué se juega quien la deja vacía."""
        text = ENV_EXAMPLE.read_text(encoding="utf-8")

        assert "API_KEY=" in text
        assert "puede crear contratos" in text
