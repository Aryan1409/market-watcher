"""APScheduler setup: runs the price check on a fixed interval."""
from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler

from app.config import settings
from app.watcher import run_check

logger = logging.getLogger("market_watcher")

scheduler = BackgroundScheduler(timezone="UTC")


def start_scheduler() -> None:
    """Register the recurring job and start the scheduler."""
    scheduler.add_job(
        run_check,
        trigger="interval",
        minutes=settings.poll_interval_minutes,
        id="price_check",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()
    logger.info(
        "Scheduler started: polling %s every %d minute(s)",
        settings.stock_symbol,
        settings.poll_interval_minutes,
    )


def shutdown_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped")
