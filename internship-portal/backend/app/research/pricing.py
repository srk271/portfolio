"""Per-call cost estimate (RESEARCH_ENGINE.md §12.3)."""

from __future__ import annotations

# model -> (input, output, cache write 5m, cache read) in USD per million tokens
PRICES: dict[str, tuple[float, float, float, float]] = {
    "claude-sonnet-5-5": (2.00, 10.00, 2.50, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.125, 0.01),
    "claude-opus-5-5": (4.00, 20.00, 5.00, 0.20),
}
WEB_SEARCH_PRICE = 0.01  # $10 per 1,000 searches


def _num(x) -> int:
    try:
        return int(x or 0)
    except (TypeError, ValueError):
        return 0


# Unknown models are priced at the highest known rate per component, so the daily cap keeps working.
MAX_PRICES: tuple[float, float, float, float] = tuple(max(p[i] for p in PRICES.values()) for i in range(4))


def price_key(model: str | None) -> str | None:
    if not model:
        return None
    return next((m for m in PRICES if model == m or model.startswith(m)), None)


def is_priced(model: str | None) -> bool:
    return price_key(model) is not None


def estimate_cost(model: str | None, input_tokens: int, output_tokens: int, cache_creation: int, cache_read: int,
                  web_searches: int) -> float:
    key = price_key(model)
    pin, pout, pcw, pcr = PRICES[key] if key else MAX_PRICES
    return ((_num(input_tokens) * pin + _num(cache_creation) * pcw + _num(cache_read) * pcr
             + _num(output_tokens) * pout) / 1e6 + _num(web_searches) * WEB_SEARCH_PRICE)
