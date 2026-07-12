"""Thin client for Alpha Vantage's GLOBAL_QUOTE endpoint."""
from __future__ import annotations

import requests

from app.config import settings

_BASE_URL = "https://www.alphavantage.co/query"


class AlphaVantageError(RuntimeError):
    """Raised when the API response cannot be parsed into a price."""


def fetch_quote(symbol: str | None = None, timeout: int = 15) -> float:
    """Return the latest price for ``symbol`` from GLOBAL_QUOTE.

    Raises AlphaVantageError on rate limits, empty responses, or bad payloads.
    """
    symbol = symbol or settings.stock_symbol
    params = {
        "function": "GLOBAL_QUOTE",
        "symbol": symbol,
        "apikey": settings.alpha_vantage_api_key,
    }
    resp = requests.get(_BASE_URL, params=params, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()

    # Alpha Vantage signals throttling / errors with these keys.
    if "Note" in data or "Information" in data:
        raise AlphaVantageError(
            data.get("Note") or data.get("Information") or "rate limited"
        )
    if "Error Message" in data:
        raise AlphaVantageError(data["Error Message"])

    quote = data.get("Global Quote") or {}
    raw_price = quote.get("05. price")
    if not raw_price:
        raise AlphaVantageError(
            f"No price in response for symbol '{symbol}': {data!r}"
        )

    try:
        return float(raw_price)
    except (TypeError, ValueError) as exc:
        raise AlphaVantageError(f"Unparseable price '{raw_price}'") from exc
