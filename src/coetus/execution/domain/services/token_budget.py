"""Reglas puras del presupuesto de una ejecución: su techo de tokens y su coste."""
from coetus.shared.domain.token_usage import TokenUsage

NO_CEILING = 0
TOKENS_PER_MILLION = 1_000_000
PRICE_DECIMALS = 6


def token_budget_exhausted(spent: TokenUsage, max_tokens: int) -> bool:
    """Si el gasto acumulado ya alcanzó el techo (0 significa sin techo)."""
    if max_tokens <= NO_CEILING:
        return False
    return spent.total >= max_tokens


def estimated_cost(tokens: TokenUsage, price_per_million_tokens: float) -> float | None:
    """Coste estimado en dólares, o None si no hay precio configurado."""
    if price_per_million_tokens <= 0:
        return None
    return round(tokens.total * price_per_million_tokens / TOKENS_PER_MILLION, PRICE_DECIMALS)
