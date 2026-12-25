"""Small, testable status mapping for persisted market-provider runs."""

from datetime import date, timedelta

# Long enough to pass over the Lunar New Year closure without a false alarm.
# frontend/lib/freshness.ts uses the same number for the old-price notice.
STALE_AFTER_WORKING_DAYS = 10


def working_days_since(last: date, today: date) -> int:
    """Monday-to-Friday days after `last`, up to and including `today`."""
    return sum((last + timedelta(days=offset)).weekday() < 5 for offset in range(1, (today - last).days + 1))


def market_data_status(
    has_price_data: bool,
    latest_run_status: str | None,
    price_as_of: date | None = None,
    today: date | None = None,
) -> tuple[str, bool]:
    if not has_price_data:
        return "no_data", False
    # A run that succeeded weeks ago says nothing about today's data.
    too_old = (price_as_of is not None and today is not None
               and working_days_since(price_as_of, today) >= STALE_AFTER_WORKING_DAYS)
    if latest_run_status == "success" and not too_old:
        return "current", False
    return "stale", True
