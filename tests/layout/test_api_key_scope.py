"""Tests de estructura: la comprobación de la clave vive en la presentación."""
import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "coetus"
MODULES = ("agents", "tasks", "teams", "execution", "shared")
API_KEY_MODULE = SRC / "shared" / "infrastructure" / "presentation" / "api_key.py"
PURE_LAYERS = ("domain", "application")
FORBIDDEN_NAMES = ("api_key", "API_KEY", "X-API-Key")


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


def _pure_layer_files() -> list[Path]:
    """Ficheros Python de las capas domain y application de todos los módulos."""
    return sorted(
        path
        for module in MODULES
        for layer in PURE_LAYERS
        for path in (SRC / module / layer).rglob("*.py")
    )


def test_the_check_lives_in_the_presentation_layer() -> None:
    """La dependencia vive bajo shared/infrastructure/presentation y habla FastAPI."""
    assert API_KEY_MODULE.is_file()
    assert API_KEY_MODULE.parent.name == "presentation"
    assert API_KEY_MODULE.parent.parent.name == "infrastructure"
    assert "fastapi" in _imports(API_KEY_MODULE)


def test_the_api_key_never_reaches_domain_or_application() -> None:
    """Ninguna capa domain ni application de ningún módulo nombra la clave ni la cabecera."""
    offenders = [
        f"{path.relative_to(SRC)}: {name}"
        for path in _pure_layer_files()
        for name in FORBIDDEN_NAMES
        if name in path.read_text(encoding="utf-8")
    ]

    assert offenders == []
