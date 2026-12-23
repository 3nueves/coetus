"""Tests de estructura: el contrato HTTP existente queda congelado."""
from coetus.main import app

EXISTING_PAIRS = {
    ("POST", "/api/v1/agents"),
    ("GET", "/api/v1/agents"),
    ("POST", "/api/v1/tasks"),
    ("GET", "/api/v1/tasks"),
    ("GET", "/api/v1/tasks/{task_id}"),
    ("POST", "/api/v1/teams/compose"),
}
EXISTING_PREFIXES = ("/api/v1/agents", "/api/v1/tasks", "/api/v1/teams")
EXECUTION_PREFIX = "/api/v1/contracts"
EXECUTIONS_PREFIX = "/api/v1/executions"
EXPECTED_EXECUTION_PAIRS = {
    ("POST", "/api/v1/executions"),
    ("GET", "/api/v1/executions/{execution_id}"),
}
TEAMS_ASSIGN_PAIRS = {("POST", "/api/v1/teams/assign")}


def _pairs() -> set[tuple[str, str]]:
    """Pares (método, ruta) que expone la aplicación."""
    pairs: set[tuple[str, str]] = set()
    for route in app.routes:
        methods = getattr(route, "methods", None)
        if not methods:
            continue
        path = getattr(route, "path", "")
        for method in methods:
            pairs.add((method, path))
    return pairs


def test_the_existing_http_contract_is_frozen() -> None:
    """Los endpoints de agents, tasks y teams no cambian."""
    existing = {
        pair for pair in _pairs() if pair[1].startswith(EXISTING_PREFIXES)
    } - TEAMS_ASSIGN_PAIRS

    assert existing == EXISTING_PAIRS


def test_the_execution_routes_do_not_collide_with_the_existing_ones() -> None:
    """Las rutas del contrato y de la ejecución no pisan ninguna ruta existente."""
    contracts = {pair for pair in _pairs() if pair[1].startswith(EXECUTION_PREFIX)}
    executions = {pair for pair in _pairs() if pair[1].startswith(EXECUTIONS_PREFIX)}

    assert contracts
    assert executions == EXPECTED_EXECUTION_PAIRS
    assert contracts.isdisjoint(EXISTING_PAIRS)
    assert executions.isdisjoint(EXISTING_PAIRS)
    assert contracts.isdisjoint(executions)


def test_the_assign_route_does_not_collide_with_the_existing_ones() -> None:
    """La ruta de reparto global es nueva y no pisa ninguna ruta existente."""
    assign = {pair for pair in _pairs() if pair[1].startswith("/api/v1/teams/assign")}

    assert assign == TEAMS_ASSIGN_PAIRS
    assert assign.isdisjoint(EXISTING_PAIRS)
    assert assign.isdisjoint(EXPECTED_EXECUTION_PAIRS)
