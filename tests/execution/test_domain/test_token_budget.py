"""Tests de las reglas puras del presupuesto: el techo de tokens y el coste."""
import ast
import inspect
from pathlib import Path

from coetus.execution.domain.services.token_budget import (
    estimated_cost,
    token_budget_exhausted,
)
from coetus.shared.domain.token_usage import TokenUsage

MODULE = (
    Path(__file__).resolve().parents[3]
    / "src"
    / "coetus"
    / "execution"
    / "domain"
    / "services"
    / "token_budget.py"
)
FORBIDDEN_IMPORTS = ("sqlalchemy", "httpx", "structlog", "logging")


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


class TestTokenBudgetExhausted:
    def test_a_spending_below_the_ceiling_does_not_exhaust_it(self) -> None:
        """Por debajo del techo la unidad sigue ejecutándose y reparándose."""
        spent = TokenUsage(input_tokens=100, output_tokens=49)

        assert token_budget_exhausted(spent, 150) is False

    def test_reaching_the_ceiling_exhausts_it(self) -> None:
        """Al alcanzar el techo (>=) el presupuesto queda agotado."""
        spent = TokenUsage(input_tokens=100, output_tokens=50)

        assert token_budget_exhausted(spent, 150) is True

    def test_a_spending_above_the_ceiling_exhausts_it(self) -> None:
        """Un gasto por encima del techo también lo agota."""
        assert token_budget_exhausted(TokenUsage(1000, 1000), 150) is True

    def test_a_ceiling_of_zero_means_no_ceiling(self) -> None:
        """Un techo de 0 desactiva el corte: nunca está agotado."""
        assert token_budget_exhausted(TokenUsage(1_000_000, 1_000_000), 0) is False
        assert token_budget_exhausted(TokenUsage.zero(), 0) is False

    def test_a_negative_ceiling_means_no_ceiling(self) -> None:
        """Un techo negativo tampoco corta nada."""
        assert token_budget_exhausted(TokenUsage(1000, 1000), -1) is False


class TestEstimatedCost:
    def test_multiplies_the_tokens_by_the_price_over_a_million(self) -> None:
        """El coste es tokens x precio / 1000000, redondeado a 6 decimales."""
        cost = estimated_cost(TokenUsage(input_tokens=1200, output_tokens=300), 0.3)

        assert cost == 0.00045

    def test_rounds_to_six_decimals(self) -> None:
        """El redondeo a 6 decimales hace estable la respuesta y el openapi.yaml."""
        cost = estimated_cost(TokenUsage(input_tokens=1_234_567, output_tokens=0), 2.0)

        assert cost == 2.469134

    def test_a_zero_cost_with_a_price_and_no_spending(self) -> None:
        """Con precio y sin gasto el coste es 0.0, no None."""
        assert estimated_cost(TokenUsage.zero(), 3.0) == 0.0

    def test_returns_none_without_a_price(self) -> None:
        """Sin precio configurado no se informa de coste."""
        assert estimated_cost(TokenUsage(1200, 300), 0) is None
        assert estimated_cost(TokenUsage(1200, 300), -1) is None

    def test_is_never_negative_with_a_price(self) -> None:
        """Con precio, el coste de un uso nulo es cero y no negativo."""
        assert estimated_cost(TokenUsage.zero(), 0.3) == 0.0


class TestTokenBudgetIsPure:
    def test_the_two_rules_are_synchronous(self) -> None:
        """Las dos reglas son síncronas: el dominio no necesita IO."""
        assert inspect.iscoroutinefunction(token_budget_exhausted) is False
        assert inspect.iscoroutinefunction(estimated_cost) is False

    def test_the_module_imports_no_frameworks_and_no_logging(self) -> None:
        """El módulo del presupuesto es puro: sin base de datos, red ni logger."""
        offenders = [
            name for name in _imports(MODULE) if name.split(".")[0] in FORBIDDEN_IMPORTS
        ]

        assert offenders == []
        assert "print(" not in MODULE.read_text(encoding="utf-8")
