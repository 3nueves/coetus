"""Tests de estructura: el alcance del módulo execution (contrato y ejecución)."""
import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "coetus"
EXECUTION = SRC / "execution"
COMMANDS = EXECUTION / "application" / "commands"
ADAPTERS = EXECUTION / "infrastructure" / "adapters"
PURE_LAYERS = (EXECUTION / "domain", EXECUTION / "application")
FORBIDDEN_NETWORK = ("httpx", "requests", "aiohttp")
FORBIDDEN_PROCESSES = ("subprocess",)
FORBIDDEN_MODEL_HINTS = ("llm", "classifier", "openai", "anthropic")
COMMAND_NAMES = [
    "create_contract.py",
    "deliver_unit.py",
    "launch_execution.py",
    "reserve_artifact.py",
]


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


def test_execution_domain_and_application_do_not_import_network_or_processes() -> None:
    """El dominio y la aplicación de execution no salen a la red ni lanzan procesos."""
    offenders = [
        f"{path.name}: {name}"
        for path in _python_files(PURE_LAYERS)
        for name in _imports(path)
        if name.split(".")[0] in FORBIDDEN_NETWORK + FORBIDDEN_PROCESSES
    ]

    assert offenders == []


def test_execution_domain_and_application_do_not_shell_out_or_call_a_model() -> None:
    """El dominio y la aplicación no usan el shell ni ningún adaptador de modelo."""
    offenders: list[str] = []
    for path in _python_files(PURE_LAYERS):
        source = path.read_text(encoding="utf-8")
        if "os.system" in source or "os.popen" in source:
            offenders.append(path.name)
        offenders.extend(
            f"{path.name}: {name}"
            for name in _imports(path)
            if any(hint in name.lower() for hint in FORBIDDEN_MODEL_HINTS)
        )

    assert offenders == []


def test_only_the_adapters_use_the_network_or_launch_processes() -> None:
    """Los únicos ficheros de execution que usan red o lanzan procesos son los adaptadores."""
    offenders = [
        f"{path.relative_to(EXECUTION)}: {name}"
        for path in _python_files((EXECUTION,))
        if ADAPTERS not in path.parents
        for name in _imports(path)
        if name.split(".")[0] in FORBIDDEN_NETWORK + FORBIDDEN_PROCESSES
    ]

    assert offenders == []


def test_only_the_model_adapters_use_the_network() -> None:
    """Los únicos adaptadores de execution que usan red son los dos del modelo."""
    network = sorted(
        path.name
        for path in ADAPTERS.glob("*.py")
        if any(name.split(".")[0] in FORBIDDEN_NETWORK for name in _imports(path))
    )
    processes = sorted(
        path.name
        for path in ADAPTERS.glob("*.py")
        if any(name.split(".")[0] in FORBIDDEN_PROCESSES for name in _imports(path))
    )

    assert network == ["llm_agent_runner.py", "llm_contract_drafter.py"]
    assert processes == []


def test_creation_is_the_only_writer_of_the_structure() -> None:
    """Los comandos de execution son exactamente los cuatro previstos."""
    names = sorted(
        path.name for path in COMMANDS.glob("*.py") if path.name != "__init__.py"
    )

    assert names == COMMAND_NAMES


def test_launching_an_execution_does_not_write_the_structure() -> None:
    """Solo create_contract declara unidades e interfaces; lanzar no las toca."""
    launch = (COMMANDS / "launch_execution.py").read_text(encoding="utf-8")

    assert "Unit(" not in launch
    assert "InterfaceDeclaration(" not in launch
    assert "save(contract" not in launch
