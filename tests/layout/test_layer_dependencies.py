"""Tests de estructura: la regla de dependencia entre capas."""
import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "coetus"
MODULES = ("agents", "tasks", "teams", "execution", "shared")
FORBIDDEN_OUTER_LAYERS = (".infrastructure", ".application")
FORBIDDEN_THIRD_PARTY = ("sqlalchemy", "fastapi", "httpx", "structlog", "logging", "pydantic")


def _domain_files() -> list[Path]:
    """Ficheros Python de la capa de dominio de todos los módulos."""
    return sorted(
        path for module in MODULES for path in (SRC / module / "domain").rglob("*.py")
    )


def _application_files() -> list[Path]:
    """Ficheros Python de la capa de aplicación de todos los módulos."""
    return sorted(
        path for module in MODULES for path in (SRC / module / "application").rglob("*.py")
    )


def _imports(path: Path) -> list[str]:
    """Módulos importados por un fichero."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    return names


def test_domain_files_exist() -> None:
    """Los cuatro módulos tienen capa de dominio."""
    assert _domain_files()


def test_domain_does_not_import_outer_layers() -> None:
    """El dominio no importa infrastructure ni application de ningún módulo."""
    offenders = [
        f"{path.name}: {name}"
        for path in _domain_files()
        for name in _imports(path)
        if any(fragment in name for fragment in FORBIDDEN_OUTER_LAYERS)
    ]
    assert offenders == []


def test_application_does_not_import_infrastructure() -> None:
    """Ninguna capa application importa infrastructure, ni la suya ni la de otro módulo."""
    offenders = [
        f"{path.name}: {name}"
        for path in _application_files()
        for name in _imports(path)
        if ".infrastructure" in name
    ]

    assert offenders == []


def test_domain_does_not_import_frameworks_or_logging() -> None:
    """El dominio no importa frameworks, drivers ni logging."""
    offenders = [
        f"{path.name}: {name}"
        for path in _domain_files()
        for name in _imports(path)
        if name.split(".")[0] in FORBIDDEN_THIRD_PARTY
    ]
    assert offenders == []


def test_domain_does_not_use_print() -> None:
    """El dominio no escribe por stdout."""
    offenders = [
        path.name
        for path in _domain_files()
        if "print(" in path.read_text(encoding="utf-8")
    ]
    assert offenders == []
