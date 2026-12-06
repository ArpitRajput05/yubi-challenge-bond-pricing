"""Business-day calendars and adjustment conventions."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum


class BDC(str, Enum):
    UNADJUSTED = "UNADJUSTED"
    FOLLOWING = "FOLLOWING"
    MODIFIED_FOLLOWING = "MODIFIED_FOLLOWING"
    PRECEDING = "PRECEDING"

    @classmethod
    def parse(cls, text: str) -> "BDC":
        return cls(text.strip().upper().replace(" ", "_"))


@dataclass(frozen=True)
class Calendar:
    """Saturday/Sunday weekends plus an optional set of holidays."""

    name: str = "WEEKENDS"
    holidays: frozenset = field(default_factory=frozenset)

    def is_business_day(self, d: date) -> bool:
        return d.weekday() < 5 and d not in self.holidays

    def _roll(self, d: date, step: int) -> date:
        while not self.is_business_day(d):
            d += timedelta(days=step)
        return d

    def adjust(self, d: date, bdc: BDC) -> date:
        if bdc is BDC.UNADJUSTED:
            return d
        if bdc is BDC.FOLLOWING:
            return self._roll(d, 1)
        if bdc is BDC.PRECEDING:
            return self._roll(d, -1)
        if bdc is BDC.MODIFIED_FOLLOWING:
            f = self._roll(d, 1)
            return f if f.month == d.month else self._roll(d, -1)
        raise ValueError(f"Unknown BDC {bdc}")

    def add_business_days(self, d: date, n: int) -> date:
        step = 1 if n >= 0 else -1
        left = abs(n)
        while left:
            d += timedelta(days=step)
            if self.is_business_day(d):
                left -= 1
        return d


def demo_india_calendar(first_year: int = 2020, last_year: int = 2060) -> Calendar:
    """DEMO ONLY: weekends + a few fixed-date Indian national holidays."""
    days = []
    for y in range(first_year, last_year + 1):
        days += [date(y, 1, 26), date(y, 8, 15), date(y, 10, 2), date(y, 12, 25)]
    return Calendar("DEMO-INDIA", frozenset(days))
