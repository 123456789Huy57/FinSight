"""Run the scheduled refresh as independent steps.

    python -m scripts.daily_sync                 every step, needs a price provider
    python -m scripts.daily_sync --only news     RSS news only, no price provider

A failed step does not stop the others. The process exits with 1 when any
requested step failed, so a scheduled run cannot look healthy by accident.
"""

import argparse
import asyncio
import re
import traceback
import uuid
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.config import settings
from db.models import ProviderJobRun
from db.session import AsyncSessionLocal
from jobs.compute_event_studies import compute_news_event_studies
from jobs.ingest_news import ingest_news
from jobs.ingest_quotes import ingest_quote_board
from jobs.ingest_symbols import ingest_symbols
from jobs.sync_universe import sync_universe_batch
from worker import validate_provider_ready

BACKEND = Path(__file__).resolve().parents[1]
URL = re.compile(r"\b[a-z][a-z0-9+.-]*://\S+", re.I)


async def _news() -> dict[str, Any]:
    result = await ingest_news()
    # fetch_news_items skips a feed that fails, so "nothing fetched" is the only
    # sign that every feed is down.
    if not result.get("fetched"):
        raise RuntimeError("No news item was fetched: every RSS feed failed or NEWS_FEED_ENABLED is false")
    return result


async def _symbols() -> dict[str, Any]:
    return {"symbols": await ingest_symbols()}


# Order matters: prices need the symbol directory, studies need prices and news.
STEPS: dict[str, Callable[[], Awaitable[dict[str, Any]]]] = {
    "symbols": _symbols,
    "quotes": ingest_quote_board,
    "news": _news,
    "history": lambda: sync_universe_batch(batch_size=50),
    "studies": compute_news_event_studies,
}
NEEDS_PROVIDER = {"symbols", "quotes", "history"}


def describe_error(exc: Exception) -> str:
    """Text that is safe for a public log and for the database.

    Driver errors can quote the host, user or query, so only messages raised
    on purpose in this repo (RuntimeError, ValueError) are kept.
    """
    where = next((f"{Path(frame.filename).name}:{frame.lineno}" for frame in reversed(traceback.extract_tb(exc.__traceback__))
                  if Path(frame.filename).is_relative_to(BACKEND)), "")
    text = type(exc).__name__ + (f" at {where}" if where else "")
    if type(exc) in (RuntimeError, ValueError) and exc.args:
        text += f": {URL.sub('<url>', str(exc).splitlines()[0])[:200]}"
    return text


async def _record(step: str, started_at: datetime, status: str, summary: dict | None, error: str | None) -> None:
    """Keep one row per step. Failing to write it must not hide the step's own result."""
    try:
        async with AsyncSessionLocal.begin() as session:
            session.add(ProviderJobRun(
                id=str(uuid.uuid4()), source="rss" if step == "news" else settings.market_provider.lower(),
                job_name=f"daily-{step}", status=status, started_at=started_at,
                finished_at=datetime.now(timezone.utc), summary=summary, error=error,
            ))
    except Exception as exc:
        print(f"{step}: result was not stored ({describe_error(exc)})", flush=True)


async def run(only: list[str] | None = None) -> dict[str, str]:
    """Run the requested steps in order and return each step's status."""
    selected = [name for name in STEPS if only is None or name in only]
    if NEEDS_PROVIDER.intersection(selected):
        validate_provider_ready()
        if settings.market_provider.lower() != "vnstock":
            raise RuntimeError("Price steps require MARKET_PROVIDER=vnstock")

    statuses: dict[str, str] = {}
    for name in selected:
        started_at = datetime.now(timezone.utc)
        try:
            summary, error = await STEPS[name](), None
            statuses[name] = "success"
        except Exception as exc:
            summary, error = None, describe_error(exc)
            statuses[name] = "failed"
        print(f"{name}: {statuses[name]} {error or summary}", flush=True)
        await _record(name, started_at, statuses[name], summary, error)
    return statuses


def parse_steps(value: str) -> list[str]:
    names = [name.strip() for name in value.split(",") if name.strip()]
    unknown = [name for name in names if name not in STEPS]
    if unknown or not names:
        raise argparse.ArgumentTypeError(f"choose from {', '.join(STEPS)}")
    return names


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", type=parse_steps, help=f"comma-separated steps: {', '.join(STEPS)}")
    args = parser.parse_args(argv)
    try:
        statuses = asyncio.run(run(args.only))
    except RuntimeError as exc:
        print(f"Daily sync did not start: {describe_error(exc)}", flush=True)
        return 1
    return 1 if "failed" in statuses.values() else 0


if __name__ == "__main__":
    raise SystemExit(main())
