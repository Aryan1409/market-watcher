"""FastAPI application exposing /status and /run, plus the background poller."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from sqlalchemy import select

from app.config import settings
from app.database import SessionLocal, init_db
from app.models import Alert, PriceRecord
from app.scheduler import shutdown_scheduler, start_scheduler
from app.watcher import run_check

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("market_watcher")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    # Run one check immediately so /status has data right away.
    run_check()
    start_scheduler()
    try:
        yield
    finally:
        shutdown_scheduler()


app = FastAPI(title="market-watcher", lifespan=lifespan)

_INDEX_HTML = Path(__file__).resolve().parent.parent / "templates" / "index.html"


@app.get("/", response_class=HTMLResponse)
def dashboard() -> str:
    """Serve the minimal single-page dashboard (populated client-side from /status)."""
    return _INDEX_HTML.read_text(encoding="utf-8")


@app.get("/status")
def status() -> dict:
    """Latest price, last check time, and recent alerts."""
    symbol = settings.stock_symbol
    with SessionLocal() as session:
        latest = session.execute(
            select(PriceRecord)
            .where(PriceRecord.symbol == symbol)
            .order_by(PriceRecord.checked_at.desc())
            .limit(1)
        ).scalar_one_or_none()

        recent_alerts = session.execute(
            select(Alert)
            .where(Alert.symbol == symbol)
            .order_by(Alert.created_at.desc())
            .limit(10)
        ).scalars().all()

    return {
        "symbol": symbol,
        "threshold_pct": settings.price_threshold_pct,
        "poll_interval_minutes": settings.poll_interval_minutes,
        "latest_price": latest.price if latest else None,
        "last_checked_at": latest.checked_at.isoformat() if latest else None,
        "recent_alerts": [
            {
                "previous_price": a.previous_price,
                "current_price": a.current_price,
                "change_pct": round(a.change_pct, 4),
                "message": a.message,
                "created_at": a.created_at.isoformat(),
            }
            for a in recent_alerts
        ],
    }


@app.post("/run")
def run_now() -> dict:
    """Trigger a single price check immediately and return its result."""
    return run_check()
