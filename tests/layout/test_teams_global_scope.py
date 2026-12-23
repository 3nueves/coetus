"""Tests de estructura: el alcance del reparto global del módulo teams."""
import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "coetus"
TEAMS = SRC / "teams"
PURE_LAYERS = (TEAMS / "domain", TEAMS / "application")
ASSIGN_COMMAND = TEAMS / "application" / "commands" / "assign_teams.py"
FORBIDDEN_NETWORK = ("httpx", "requests", "aiohttp")
FORBIDDEN_PROCESSES = ("subprocess",)
FORBIDDEN_AFFINITY_HINTS = ("ARCHETYPE_RELATIONS", "AFFINITY_WEIGHTS")


def _python_files(directories: tuple[Path, ...]) -> list[Path]:
    """Todos los ficheros Python de esas carpetas."""
    return sorted(path for directory in directories for path in directory.rglob("*.py"))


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


def test_the_global_reparto_does_not_use_network_or_processes() -> None:
    """El dominio y la aplicación de teams no salen a la red ni lanzan procesos."""
    offenders = [
        f"{path.name}: {name}"
        for path in _python_files(PURE_LAYERS)
        for name in _imports(path)
        if name.split(".")[0] in FORBIDDEN_NETWORK + FORBIDDEN_PROCESSES
    ]

    assert offenders == []


def test_the_global_reparto_reads_through_local_ports() -> None:
    """El comando global importa los puertos locales y no la infraestructura."""
    imports = _imports(ASSIGN_COMMAND)

    assert any(name.startswith("coetus.teams.application.interfaces") for name in imports)
    assert not any(".infrastructure" in name for name in imports)


def test_the_global_reparto_reuses_the_pure_composition() -> None:
    """El comando global usa `compose_team` y no reimplementa la afinidad."""
    source = ASSIGN_COMMAND.read_text(encoding="utf-8")
    imports = _imports(ASSIGN_COMMAND)

    assert "coetus.teams.domain.services.composition" in imports
    assert all(hint not in source for hint in FORBIDDEN_AFFINITY_HINTS)
