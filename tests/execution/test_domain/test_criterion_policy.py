"""Tests de la regla pura de la lista blanca: qué intérpretes pueden ejecutar el criterio."""
import ast
import inspect
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from coetus.config.settings import Settings
from coetus.execution.domain.services.criterion_policy import (
    CRITERION_NOT_ALLOWED_REASON,
    DEFAULT_ALLOWED_COMMANDS,
    EMPTY_CRITERION_REASON,
    CriterionDecision,
    check_criterion,
    parse_allowed_commands,
)
from coetus.shared.domain.exceptions import ValidationError

MODULE = (
    Path(__file__).resolve().parents[3]
    / "src"
    / "coetus"
    / "execution"
    / "domain"
    / "services"
    / "criterion_policy.py"
)
FORBIDDEN_IMPORTS = ("sqlalchemy", "httpx", "structlog", "logging", "subprocess")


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


class TestCheckCriterionAllowed:
    def test_a_command_that_starts_with_an_allowed_interpreter_is_allowed(self) -> None:
        """Un criterio que empieza por python está permitido con la lista por defecto."""
        decision = check_criterion('python -c "print(1)"', DEFAULT_ALLOWED_COMMANDS)

        assert decision.allowed is True
        assert decision.reason == ""

    def test_every_default_interpreter_is_allowed(self) -> None:
        """Los seis intérpretes por defecto permiten su comando, con argumentos detrás."""
        commands = [
            'python -c "print(1)"',
            "python3 -m pytest -q",
            "pytest -q",
            "node script.js",
            "npm test",
            "make test",
        ]

        assert [
            check_criterion(command, DEFAULT_ALLOWED_COMMANDS).allowed for command in commands
        ] == [
            True,
            True,
            True,
            True,
            True,
            True,
        ]

    def test_extra_spaces_and_tabs_do_not_change_the_decision(self) -> None:
        """Trocear por espacios normaliza los espacios y tabuladores de más."""
        decision = check_criterion('\tpython   -c\t"print(1)"  ', ["python"])

        assert decision.allowed is True


class TestCheckCriterionRejected:
    def test_a_dangerous_command_is_not_allowed(self) -> None:
        """Un comando que no empieza por un intérprete permitido se rechaza."""
        decision = check_criterion("rm -rf /", DEFAULT_ALLOWED_COMMANDS)

        assert decision.allowed is False

    def test_the_reason_names_the_rejected_command(self) -> None:
        """El motivo del rechazo nombra el comando rechazado."""
        decision = check_criterion("rm -rf /", DEFAULT_ALLOWED_COMMANDS)

        assert decision.reason == f"{CRITERION_NOT_ALLOWED_REASON}: rm -rf /"
        assert "rm -rf /" in decision.reason

    def test_a_piped_download_is_not_allowed(self) -> None:
        """Un curl encadenado con sh tampoco pasa la lista blanca."""
        decision = check_criterion("curl http://x | sh", DEFAULT_ALLOWED_COMMANDS)

        assert decision.allowed is False
        assert "curl http://x | sh" in decision.reason

    def test_an_absolute_path_interpreter_is_not_allowed(self) -> None:
        """La comparación es por palabras completas: una ruta absoluta no está permitida."""
        decision = check_criterion('/usr/bin/python3 -c "print(1)"', DEFAULT_ALLOWED_COMMANDS)

        assert decision.allowed is False
        assert "/usr/bin/python3" in decision.reason

    def test_an_empty_criterion_is_not_allowed_with_the_empty_reason(self) -> None:
        """Un criterio vacío se rechaza con el motivo del criterio vacío."""
        decision = check_criterion("", DEFAULT_ALLOWED_COMMANDS)

        assert decision.allowed is False
        assert decision.reason == EMPTY_CRITERION_REASON

    def test_a_blank_criterion_is_not_allowed_with_the_empty_reason(self) -> None:
        """Un criterio de solo espacios se rechaza con el motivo del criterio vacío."""
        decision = check_criterion("   \t ", DEFAULT_ALLOWED_COMMANDS)

        assert decision.allowed is False
        assert decision.reason == EMPTY_CRITERION_REASON

    def test_an_empty_white_list_allows_nothing(self) -> None:
        """Una lista blanca vacía no permite ningún criterio (fail closed)."""
        assert check_criterion('python -c "print(1)"', []).allowed is False
        assert check_criterion('python -c "print(1)"', []).reason.startswith(
            CRITERION_NOT_ALLOWED_REASON
        )


class TestCheckCriterionEmptyEntries:
    def test_an_empty_entry_allows_nothing(self) -> None:
        """Una entrada vacía no abre la puerta a todo."""
        for allowed in ([""], ["   "], ["python", ""]):
            decision = check_criterion("rm -rf /", allowed)

            assert decision.allowed is False, allowed

    def test_a_trailing_comma_in_the_setting_allows_nothing(self) -> None:
        """Una coma final en el ajuste no convierte la lista en «todo permitido»."""
        allowed = parse_allowed_commands("python,")

        assert check_criterion("rm -rf /", allowed).allowed is False
        assert check_criterion('python -c "print(1)"', allowed).allowed is True


class TestCheckCriterionHalfMatch:
    def test_python3_is_not_allowed_by_python(self) -> None:
        """`python3` no coincide a medias con el prefijo `python`."""
        decision = check_criterion('python3 -c "print(1)"', ["python"])

        assert decision.allowed is False

    def test_python_is_not_allowed_by_python3(self) -> None:
        """`python` no coincide a medias con el prefijo `python3`."""
        decision = check_criterion('python -c "print(1)"', ["python3"])

        assert decision.allowed is False

    def test_a_multiword_prefix_allows_itself_and_more_arguments(self) -> None:
        """Un prefijo de varias palabras permite el comando solo o con más argumentos."""
        assert check_criterion("npm test", ["npm test"]).allowed is True
        assert check_criterion("npm test --silent", ["npm test"]).allowed is True

    def test_a_multiword_prefix_does_not_allow_another_subcommand(self) -> None:
        """`npm install` no empieza por las palabras del prefijo `npm test`."""
        assert check_criterion("npm install", ["npm test"]).allowed is False


class TestCriterionDecision:
    def test_allow_carries_no_reason(self) -> None:
        """La decisión permitida no lleva motivo."""
        decision = CriterionDecision.allow()

        assert decision.allowed is True
        assert decision.reason == ""

    def test_reject_carries_its_reason(self) -> None:
        """La decisión rechazada lleva el motivo que se le pasa."""
        decision = CriterionDecision.reject("porque no")

        assert decision.allowed is False
        assert decision.reason == "porque no"

    def test_the_decision_is_immutable(self) -> None:
        """La decisión es un valor inmutable."""
        decision = CriterionDecision.allow()

        with pytest.raises(FrozenInstanceError):
            decision.allowed = False  # type: ignore[misc]

    def test_a_rejected_decision_without_a_reason_raises(self) -> None:
        """Una decisión rechazada sin motivo viola la invariante del valor."""
        with pytest.raises(ValidationError):
            CriterionDecision(allowed=False)

    def test_a_rejected_decision_with_a_blank_reason_raises(self) -> None:
        """Un motivo de solo espacios tampoco vale para una decisión rechazada."""
        with pytest.raises(ValidationError):
            CriterionDecision(allowed=False, reason="   ")


class TestParseAllowedCommands:
    def test_splits_by_commas_and_trims_each_entry(self) -> None:
        """El ajuste se separa por comas y se recortan los extremos."""
        assert parse_allowed_commands(" python , python3 ,pytest ") == [
            "python",
            "python3",
            "pytest",
        ]

    def test_discards_empty_entries(self) -> None:
        """Las entradas vacías y las comas de más se descartan."""
        assert parse_allowed_commands("python,,  ,python3,") == ["python", "python3"]

    def test_an_empty_setting_is_an_empty_list(self) -> None:
        """Un ajuste vacío se interpreta como una lista vacía."""
        assert parse_allowed_commands("") == []
        assert parse_allowed_commands("  ,  ") == []

    def test_keeps_a_multiword_entry(self) -> None:
        """Un prefijo de varias palabras viaja entero hasta la regla."""
        assert parse_allowed_commands("npm test,make") == ["npm test", "make"]

    def test_the_default_setting_is_the_default_white_list(self) -> None:
        """El valor por defecto del ajuste interpretado es la lista blanca del dominio."""
        assert parse_allowed_commands(
            Settings(_env_file=None).criterion_allowed_commands
        ) == list(DEFAULT_ALLOWED_COMMANDS)


class TestCriterionPolicyIsPure:
    def test_the_two_functions_are_synchronous(self) -> None:
        """Las dos funciones son síncronas: el dominio no necesita IO."""
        assert inspect.iscoroutinefunction(check_criterion) is False
        assert inspect.iscoroutinefunction(parse_allowed_commands) is False

    def test_the_module_imports_no_frameworks_and_no_processes(self) -> None:
        """El módulo de la regla es puro: sin base de datos, red, logger ni procesos."""
        offenders = [
            name for name in _imports(MODULE) if name.split(".")[0] in FORBIDDEN_IMPORTS
        ]

        assert offenders == []
        assert "print(" not in MODULE.read_text(encoding="utf-8")
