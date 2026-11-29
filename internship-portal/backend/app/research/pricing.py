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


def estimate_cost(model: str | None, input_tokens: int, output_tokens: int, cache_creation: int, cache_read: int,
                  web_searches: int) -> float | None:
    if not model:
        return None
    key = next((m for m in PRICES if model == m or model.startswith(m)), None)
    if key is None:
        return None
    pin, pout, pcw, pcr = PRICES[key]
    return ((_num(input_tokens) * pin + _num(cache_creation) * pcw + _num(cache_read) * pcr
             + _num(output_tokens) * pout) / 1e6 + _num(web_searches) * WEB_SEARCH_PRICE)
