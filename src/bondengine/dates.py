"""Small date helpers (month arithmetic with end-of-month handling)."""
from __future__ import annotations

import calendar as _cal
from datetime import date


def is_month_end(d: date) -> bool:
    return d.day == _cal.monthrange(d.year, d.month)[1]


def add_months(d: date, n: int, eom: bool = False) -> date:
    """Add n months to d.

    eom=True  -> result snaps to the last day of the target month.
    eom=False -> day is kept, clamped to the month length (31 Jan + 1M = 28/29 Feb).
    Always computed from the ORIGINAL date (never iteratively) so errors cannot drift.
    """
    total = d.year * 12 + (d.month - 1) + n
    year, month0 = divmod(total, 12)
    month = month0 + 1
    last = _cal.monthrange(year, month)[1]
    day = last if eom else min(d.day, last)
    return date(year, month, day)
