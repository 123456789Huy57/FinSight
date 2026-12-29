"""How many AI questions the site answers, so nobody can spend the model key without a limit.

Counts live in this process and start again when it restarts. The per-person limit
only shares turns fairly: the address comes from a header that a visitor can forge.
The daily limit for the whole site is what caps the cost, and it also means one
person can use up everybody's turns for that day.
"""

import threading
from datetime import datetime, timedelta, timezone

from fastapi import Request

PER_PERSON_PER_MINUTE = 20
PER_DAY = 200
VIETNAM = timezone(timedelta(hours=7))

_lock = threading.Lock()
_recent: dict[str, list[datetime]] = {}
_day: tuple[str, int] = ("", 0)


class OutOfTurns(Exception):
    """A message that can be shown to the reader."""


def reset() -> None:
    global _day
    with _lock:
        _recent.clear()
        _day = ("", 0)


def person_of(request: Request) -> str:
    """The visitor's address as the Next.js proxy saw it, or the direct caller."""
    forwarded = request.headers.get("x-finsight-client", "").strip()
    return forwarded[:64] or (request.client.host if request.client else "unknown")


def take_turn(person: str, now: datetime | None = None) -> None:
    global _day
    now = now or datetime.now(timezone.utc)
    today = now.astimezone(VIETNAM).date().isoformat()
    since = now - timedelta(minutes=1)
    with _lock:
        for key in [key for key, stamps in _recent.items() if stamps[-1] <= since]:
            del _recent[key]
        used = _day[1] if _day[0] == today else 0
        stamps = [stamp for stamp in _recent.get(person, []) if stamp > since]
        if len(stamps) >= PER_PERSON_PER_MINUTE:
            raise OutOfTurns(f"Bạn đã hỏi {PER_PERSON_PER_MINUTE} lần trong một phút. Hãy đợi một phút rồi hỏi tiếp.")
        if used >= PER_DAY:
            raise OutOfTurns(f"Hôm nay web đã dùng hết {PER_DAY} lượt hỏi AI. Hãy quay lại vào ngày mai.")
        _recent[person] = [*stamps, now]
        _day = (today, used + 1)
