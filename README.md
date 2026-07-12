# market-watcher

A small service that polls [Alpha Vantage](https://www.alphavantage.co/)'s
`GLOBAL_QUOTE` endpoint on a schedule, stores price history in SQLite, and logs
a clear console **alert** whenever a symbol's price moves more than a
configurable percentage since the previous check. It ships with a FastAPI HTTP
interface for inspecting status and triggering checks on demand.

## Features

- Polls a configurable stock symbol (default `RELIANCE.BSE`) every 5 minutes
  using **APScheduler**.
- Persists every quote and every alert to a local **SQLite** database via
  **SQLAlchemy**.
- Logs an unmistakable console alert when the price move meets/exceeds the
  threshold — no external notification service required.
- **FastAPI** endpoints:
  - `GET /status` — latest price, last check time, and recent alerts as JSON.
  - `POST /run` — run one check immediately.

## Architecture

```
                         ┌──────────────────────────┐
                         │        FastAPI app        │
                         │        (app/main.py)      │
    HTTP GET /status ───▶│                           │
    HTTP POST /run  ────▶│  reads DB / calls run()   │
                         └────────────┬──────────────┘
                                      │ starts on lifespan
                                      ▼
                         ┌──────────────────────────┐
   every 5 min ─────────▶│   APScheduler background  │
                         │   job (app/scheduler.py)  │
                         └────────────┬──────────────┘
                                      │ calls
                                      ▼
                         ┌──────────────────────────┐
                         │   run_check (app/watcher) │
                         │  1. fetch quote           │──▶ Alpha Vantage API
                         │  2. compare to last price │      (app/alpha_vantage.py)
                         │  3. store price + alert   │
                         │  4. log alert if breached │
                         └────────────┬──────────────┘
                                      ▼
                         ┌──────────────────────────┐
                         │   SQLite via SQLAlchemy   │
                         │  price_records / alerts   │
                         │  (app/models, app/database)│
                         └──────────────────────────┘
```

### Modules

| File                    | Responsibility                                             |
| ----------------------- | ---------------------------------------------------------- |
| `app/config.py`         | Loads settings from `.env` via pydantic-settings.          |
| `app/alpha_vantage.py`  | Fetches and parses the `GLOBAL_QUOTE` response.            |
| `app/models.py`         | SQLAlchemy ORM models: `PriceRecord`, `Alert`.             |
| `app/database.py`       | Engine, session factory, table creation.                  |
| `app/watcher.py`        | One poll cycle: fetch → store → compare → alert.           |
| `app/scheduler.py`      | APScheduler background job on a fixed interval.            |
| `app/main.py`           | FastAPI app, endpoints, and scheduler lifecycle.          |

The same `run_check()` function powers both the scheduled job and `POST /run`,
so on-demand and periodic checks behave identically. Comparison is always
against the **last stored price** for the symbol, so alerts fire on the move
between consecutive checks.

## Setup

1. **Clone / enter the project directory**, then create a virtual environment:

   ```bash
   python -m venv .venv
   # Windows:      .venv\Scripts\activate
   # macOS/Linux:  source .venv/bin/activate
   ```

2. **Install dependencies:**

   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment.** Copy the example and add your API key
   ([get a free key here](https://www.alphavantage.co/support/#api-key)):

   ```bash
   cp .env.example .env
   ```

   | Variable                 | Default            | Description                                   |
   | ------------------------ | ------------------ | --------------------------------------------- |
   | `ALPHA_VANTAGE_API_KEY`  | `demo`             | Your Alpha Vantage API key.                   |
   | `STOCK_SYMBOL`           | `RELIANCE.BSE`     | Symbol to poll (GLOBAL_QUOTE format).         |
   | `PRICE_THRESHOLD_PCT`    | `2.0`              | Alert when move ≥ this percent since last check. |
   | `POLL_INTERVAL_MINUTES`  | `5`                | Polling interval.                             |
   | `DATABASE_URL`           | `sqlite:///market_watcher.db` | SQLAlchemy database URL.          |

4. **Run the app:**

   ```bash
   uvicorn app.main:app --reload
   ```

   On startup it initializes the database, performs one immediate check, and
   starts the 5-minute scheduler.

## Usage

Check current status:

```bash
curl http://127.0.0.1:8000/status
```

```json
{
  "symbol": "RELIANCE.BSE",
  "threshold_pct": 2.0,
  "poll_interval_minutes": 5,
  "latest_price": 1234.55,
  "last_checked_at": "2026-07-12T10:15:00+00:00",
  "recent_alerts": []
}
```

Trigger a check immediately:

```bash
curl -X POST http://127.0.0.1:8000/run
```

Interactive API docs are available at `http://127.0.0.1:8000/docs`.

### Example alert (console)

```
============================================================
ALERT [RELIANCE.BSE] moved UP +2.41% (1200.00 -> 1228.92), threshold=2.0%
============================================================
```

## Notes

- Alpha Vantage's free tier is rate-limited (e.g. 25 requests/day, 5/min).
  Rate-limit responses are caught and logged without crashing the poller.
- SQLite is opened with `check_same_thread=False` so the scheduler thread and
  request handlers can share one database file safely.
- Alerts require at least two data points; the very first recorded price only
  establishes a baseline.
