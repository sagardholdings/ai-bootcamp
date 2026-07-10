"""
Tests for the demo tools
========================
The tools are deliberately simple, but the loop trusts them to either
return a clean string or raise a clear error. These tests pin down both
paths, since the agent loop's error-recovery behaviour depends on tools
raising (not silently returning junk) when given bad input.
"""

from __future__ import annotations

import pytest

from tools import compound_interest, convert_currency, get_stock_price


def test_get_stock_price_known_ticker():
    out = get_stock_price.invoke({"ticker": "aapl"})
    assert "AAPL" in out
    assert "212.50" in out


def test_get_stock_price_unknown_ticker_raises():
    with pytest.raises(ValueError, match="Unknown ticker"):
        get_stock_price.invoke({"ticker": "ZZZZ"})


def test_convert_currency_roundtrip():
    out = convert_currency.invoke(
        {"amount": 100.0, "from_currency": "usd", "to_currency": "USD"}
    )
    assert "100.00 USD" in out


def test_convert_currency_cross_rate():
    out = convert_currency.invoke(
        {"amount": 100.0, "from_currency": "GBP", "to_currency": "USD"}
    )
    # 100 GBP * 1.27 = 127.00 USD
    assert "127.00 USD" in out


def test_convert_currency_unknown_raises():
    with pytest.raises(ValueError, match="Unknown currency"):
        convert_currency.invoke(
            {"amount": 1.0, "from_currency": "USD", "to_currency": "XYZ"}
        )


def test_compound_interest_basic():
    out = compound_interest.invoke(
        {"principal": 1000.0, "annual_rate": 10.0, "years": 2}
    )
    # 1000 * 1.1^2 = 1210.00
    assert "1210.00" in out


def test_compound_interest_zero_years():
    out = compound_interest.invoke(
        {"principal": 500.0, "annual_rate": 5.0, "years": 0}
    )
    assert "500.00" in out


def test_compound_interest_negative_years_raises():
    with pytest.raises(ValueError, match="non-negative"):
        compound_interest.invoke(
            {"principal": 500.0, "annual_rate": 5.0, "years": -1}
        )
