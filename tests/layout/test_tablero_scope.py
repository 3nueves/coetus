"""Tests de estructura del tablero: fuera de la API, fuera del esquema, sin recursos."""
import ast
import sys
from pathlib import Path

from coetus.execution.infrastructure.presentation.tablero_view import render_page
from coetus.main import app

SRC = Path(__file__).resolve().parents[2] / "src" / "coetus"
PRESENTATION = SRC / "execution" / "infrastructure" / "presentation"
ROUTES_TABLERO = PRESENTATION / "routes_tablero.py"
TABLERO_VIEW = PRESENTATION / "tablero_view.py"
NEW_FILES = (ROUTES_TABLERO, TABLERO_VIEW)
EXPECTED_PAIRS = {("GET", "/tablero"), ("GET", "/tablero/parcial")}
FORBIDDEN_ROUTE_IMPORTS = (
    "infrastructure.repositories",
    "infrastructure.adapters",
    "application.commands",
)
FORBIDDEN_MODEL_HINTS = ("llm", "classifier", "openai", "anthropic")
ALLOWED_TOP_LEVEL = set(sys.stdlib_module_names) | {"coetus", "fastapi"}


def _tablero_pairs() -> set[tuple[str, str]]:
    """Pares (método, ruta) que la aplicación expone bajo /tablero."""
    pairs: set[tuple[str, str]] = set()
    for route in app.routes:
        path = getattr(route, "path", "")
        if not path.startswith("/tablero"):
            continue
        for method in getattr(route, "methods", set()) or set():
            pairs.add((method, path))
    return pairs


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


def test_the_tablero_routes_are_outside_the_api_prefix_and_the_schema() -> None:
    """Las rutas del tablero son exactamente las dos GET, fuera de /api/v1 y de OpenAPI."""
    pairs = _tablero_pairs()

    assert pairs == EXPECTED_PAIRS
    assert all(not path.startswith("/api/v1") for _, path in pairs)
    paths = app.openapi()["paths"]
    assert "/tablero" not in paths
    assert "/tablero/parcial" not in paths


def test_the_tablero_router_does_not_import_repositories_adapters_or_commands() -> None:
    """El módulo de las rutas no importa repositorios, adaptadores ni comandos."""
    offenders = [
        name
        for name in _imports(ROUTES_TABLERO)
        if any(fragment in name for fragment in FORBIDDEN_ROUTE_IMPORTS)
    ]

    assert offenders == []


def test_the_new_files_import_no_third_party_but_fastapi() -> None:
    """Los dos ficheros nuevos no traen ninguna dependencia nueva."""
    offenders = [
        f"{path.name}: {name}"
        for path in NEW_FILES
        for name in _imports(path)
        if name.split(".")[0] not in ALLOWED_TOP_LEVEL
    ]

    assert offenders == []


def test_the_new_files_do_not_call_a_model() -> None:
    """Ninguno de los dos ficheros nuevos nombra un adaptador de modelo."""
    offenders = [
        f"{path.name}: {name}"
        for path in NEW_FILES
        for name in _imports(path)
        if any(hint in name.lower() for hint in FORBIDDEN_MODEL_HINTS)
    ]

    assert offenders == []


def test_the_page_references_no_external_resource() -> None:
    """El HTML servido no referencia ningún recurso externo ni ninguna hoja de estilo suelta."""
    page = render_page([], {})

    assert "http://" not in page
    assert "https://" not in page
    assert '<link rel="stylesheet"' not in page
    assert "<style>" in page
    assert "<script>" in page
