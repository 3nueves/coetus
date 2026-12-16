"""Tests del alcance del experimento: reutiliza el producto y no sale a la red.

Comprueban las reglas duras de la feature: las piezas del producto se usan (no se reimplementan),
no se llama al clasificador, no se cablea la API y los tests del experimento no tocan la red ni
lanzan procesos.
"""
import re
from pathlib import Path

from coetus.execution.application.commands.create_contract import CreateContract
from coetus.execution.application.commands.launch_execution import LaunchExecution
from coetus.execution.application.queries.get_execution import GetExecution
from coetus.execution.application.tasks.run_execution import RunExecution
from coetus.execution.domain.services.repair import budget_exhausted, next_level
from coetus.teams.domain.services.composition import compose_team
from scripts.ab_composicion import experiment, single_agent, team_contract

PACKAGE_DIR = Path(__file__).resolve().parent.parent.parent / "scripts" / "ab_composicion"
TESTS_DIR = Path(__file__).resolve().parent

REIMPLEMENTED_AFFINITY = ("ARCHETYPE_RELATIONS", "AFFINITY_WEIGHTS", "ARCHETYPE_PAIRS")
CLASSIFIER_NAMES = ("LlmTaskClassifier", "TaskClassifier")
PRESENTATION_IMPORT = "infrastructure.presentation"
NETWORK_IMPORTS = ("httpx", "subprocess")
REAL_ADAPTERS = ("LlmAgentRunner", "ShellCriterionVerifier")


def _sources(directory: Path) -> list[Path]:
    """Los ficheros Python de un directorio."""
    return sorted(directory.glob("*.py"))


def _text(path: Path) -> str:
    """El contenido de un fichero, en texto."""
    return path.read_text(encoding="utf-8")


def _imports_network_or_processes(text: str) -> bool:
    """Si el texto importa alguno de los módulos de red o de procesos."""
    alternatives = "|".join(NETWORK_IMPORTS)
    pattern = rf"^\s*(?:from|import)\s+\S*(?:{alternatives})"
    return re.search(pattern, text, re.MULTILINE) is not None


def test_the_experiment_reuses_the_product_pieces() -> None:
    """La composición, el contrato, la ejecución y las reglas de reparación son las del producto."""
    assert team_contract.compose_team is compose_team
    assert team_contract.CreateContract is CreateContract
    assert team_contract.LaunchExecution is LaunchExecution
    assert team_contract.RunExecution is RunExecution
    assert team_contract.GetExecution is GetExecution
    assert single_agent.budget_exhausted is budget_exhausted
    assert single_agent.next_level is next_level
    assert experiment.run_single_agent is single_agent.run_single_agent
    assert experiment.run_team_contract is team_contract.run_team_contract


def test_the_experiment_does_not_reimplement_the_affinity() -> None:
    """La afinidad, la cobertura y los pesos son del producto: aquí no se redefinen."""
    for path in _sources(PACKAGE_DIR):
        text = _text(path)
        for name in REIMPLEMENTED_AFFINITY:
            assert name not in text, path


def test_the_experiment_does_not_call_the_classifier() -> None:
    """El experimento no llama al clasificador: la tarea llega ya clasificada en la fixture."""
    for path in _sources(PACKAGE_DIR):
        text = _text(path)
        for name in CLASSIFIER_NAMES:
            assert name not in text, path


def test_the_experiment_does_not_wire_the_api() -> None:
    """El experimento no importa la capa de presentación: no arranca la API."""
    for path in _sources(PACKAGE_DIR):
        assert PRESENTATION_IMPORT not in _text(path), path


def test_the_tests_of_the_experiment_do_not_use_the_network_or_processes() -> None:
    """Los tests del experimento no importan red ni procesos, ni usan los adaptadores reales."""
    for path in _sources(TESTS_DIR):
        text = _text(path)
        assert not _imports_network_or_processes(text), path
        for name in REAL_ADAPTERS:
            assert f"{name}(" not in text, path
