import json

from langchain_core.tools import tool

PORTFOLIOS = {
    "demo-001": {
        "owner": "Avery Chen",
        "assets": 250_000,
        "allocation": {"equities": 60, "bonds": 30, "cash": 10},
    },
    "demo-002": {
        "owner": "Jordan Smith",
        "assets": 80_000,
        "allocation": {"equities": 40, "bonds": 40, "cash": 20},
    },
}


@tool
def get_demo_portfolio(client_id: str) -> str:
    """Return a synthetic portfolio used only by this local demo."""
    portfolio = PORTFOLIOS.get(client_id)
    if portfolio is None:
        return f"No demo portfolio found for {client_id}."
    return json.dumps(portfolio, sort_keys=True)


@tool
def calculate_management_fee(assets: float, fee_percent: float) -> str:
    """Calculate an annual management fee from assets and a percentage rate."""
    if assets < 0:
        raise ValueError("assets must be non-negative")
    if fee_percent < 0:
        raise ValueError("fee_percent must be non-negative")

    fee = assets * (fee_percent / 100)
    return f"${fee:,.2f}"


DEMO_TOOLS = (get_demo_portfolio, calculate_management_fee)
