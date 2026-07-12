"""Core polling logic: fetch a quote, persist it, and alert on large moves."""
from __future__ import annotations

import logging

from sqlalchemy import select

from app.alpha_vantage import fetch_quote
from app.config import settings
from app.database import SessionLocal
from app.models import Alert, PriceRecord

logger = logging.getLogger("market_watcher")


def _last_price(session, symbol: str) -> float | None:
    """Return the most recently stored price for ``symbol``, or None."""
    stmt = (
        select(PriceRecord.price)
        .where(PriceRecord.symbol == symbol)
        .order_by(PriceRecord.checked_at.desc())
        .limit(1)
    )
    return session.execute(stmt).scalar_one_or_none()


def run_check() -> dict:
    """Perform one poll cycle. Returns a summary dict describing the result."""
    symbol = settings.stock_symbol
    try:
        current = fetch_quote(symbol)
    except Exception as exc:  # noqa: BLE001 — network/parse/rate-limit errors
        logger.error("Failed to fetch quote for %s: %s", symbol, exc)
        return {"ok": False, "symbol": symbol, "error": str(exc)}

    with SessionLocal() as session:
        previous = _last_price(session, symbol)

        record = PriceRecord(symbol=symbol, price=current)
        session.add(record)

        alerted = False
        change_pct = 0.0
        if previous is not None and previous != 0:
            change_pct = (current - previous) / previous * 100.0
            if abs(change_pct) >= settings.price_threshold_pct:
                alerted = True
                direction = "UP" if change_pct > 0 else "DOWN"
                message = (
                    f"ALERT [{symbol}] moved {direction} {change_pct:+.2f}% "
                    f"({previous:.2f} -> {current:.2f}), "
                    f"threshold={settings.price_threshold_pct}%"
                )
                # Clear, unmissable console alert.
                logger.warning("=" * 60)
                logger.warning(message)
                logger.warning("=" * 60)
                session.add(
                    Alert(
                        symbol=symbol,
                        previous_price=previous,
                        current_price=current,
                        change_pct=change_pct,
                        message=message,
                    )
                )

        session.commit()

        if not alerted:
            if previous is None:
                logger.info("[%s] first price recorded: %.2f", symbol, current)
            else:
                logger.info(
                    "[%s] price %.2f (%+.2f%% since last check)",
                    symbol,
                    current,
                    change_pct,
                )

    return {
        "ok": True,
        "symbol": symbol,
        "price": current,
        "change_pct": round(change_pct, 4),
        "alerted": alerted,
    }
