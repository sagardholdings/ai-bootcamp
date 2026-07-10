"""
Tools for the loop-engineering demo
===================================
A small set of deterministic, financial-themed tools the agent can call
during its reasoning loop. They are intentionally simple and side-effect
free so the *loop* — not the tools — is the star of the show.

Every tool is a plain LangChain ``@tool``. That means each one carries a
name, a description, and a typed schema that the model uses to decide
*when* and *how* to call it. The agent loop in ``agent_loop.py`` is what
turns those decisions into an actual observe → think → act cycle.
"""

from __future__ import annotations

from langchain_core.tools import tool

# ---------------------------------------------------------------------------
# A tiny in-memory "market data" table so the demo runs with zero setup.
# In a real system these would be live API calls.
# ---------------------------------------------------------------------------

_PRICES: dict[str, float] = {
    "AAPL": 212.50,
    "MSFT": 449.10,
    "GOOG": 178.30,
    "TSLA": 251.40,
    "AMZN": 197.60,
}

_FX_TO_USD: dict[str, float] = {
    "USD": 1.0,
    "EUR": 1.08,
    "GBP": 1.27,
    "JPY": 0.0064,
}


@tool
def get_stock_price(ticker: str) -> str:
    """Return the latest price (in USD) for a stock ticker such as AAPL or MSFT."""
    key = ticker.strip().upper()
    if key not in _PRICES:
        known = ", ".join(sorted(_PRICES))
        raise ValueError(f"Unknown ticker {key!r}. Known tickers: {known}.")
    return f"{key} is trading at ${_PRICES[key]:.2f} USD."


@tool
def convert_currency(amount: float, from_currency: str, to_currency: str) -> str:
    """Convert an amount from one currency to another (supports USD, EUR, GBP, JPY)."""
    src = from_currency.strip().upper()
    dst = to_currency.strip().upper()
    for code in (src, dst):
        if code not in _FX_TO_USD:
            known = ", ".join(sorted(_FX_TO_USD))
            raise ValueError(f"Unknown currency {code!r}. Supported: {known}.")
    in_usd = amount * _FX_TO_USD[src]
    converted = in_usd / _FX_TO_USD[dst]
    return f"{amount:.2f} {src} = {converted:.2f} {dst}."


@tool
def compound_interest(principal: float, annual_rate: float, years: int) -> str:
    """Compute the future value of a principal compounded annually.

    ``annual_rate`` is a percentage, e.g. 5 for 5%.
    """
    if years < 0:
        raise ValueError("years must be non-negative.")
    future_value = principal * (1 + annual_rate / 100) ** years
    gain = future_value - principal
    return (
        f"{principal:.2f} at {annual_rate:.2f}% for {years} years grows to "
        f"{future_value:.2f} (a gain of {gain:.2f})."
    )


# The canonical toolset the demo agent is wired up with.
DEFAULT_TOOLS = [get_stock_price, convert_currency, compound_interest]
