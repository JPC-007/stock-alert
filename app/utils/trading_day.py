from __future__ import annotations

from datetime import date


def is_trading_day(day: date, client: object | None = None) -> bool:
    checker = getattr(client, "is_trading_day", None)
    if callable(checker):
        try:
            return bool(checker(day))
        except Exception:
            pass
    return day.weekday() < 5
