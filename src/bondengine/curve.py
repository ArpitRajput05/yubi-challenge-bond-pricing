"""Market data: zero curve and curve-based pricing / Z-spread."""
from __future__ import annotations

import math
from bisect import bisect_right
from dataclasses import dataclass
from datetime import date

from .calendars import Calendar
from .daycount import DayCount, year_fraction
from .pricer import PricingState, build_state
from .schedule import build_schedule


@dataclass(frozen=True)
class ZeroCurve:
    """Continuously-compounded zero rates, linear interpolation, flat extrapolation."""

    tenors: tuple
    rates: tuple

    def __post_init__(self) -> None:
        if not self.tenors or len(self.tenors) != len(self.rates):
            raise ValueError("tenors and rates must be non-empty and equal length")
        if any(b <= a for a, b in zip(self.tenors, self.tenors[1:])):
            raise ValueError("tenors must be strictly increasing")

    def rate(self, t: float) -> float:
        ts, rs = self.tenors, self.rates
        if t <= ts[0]:
            return rs[0]
        if t >= ts[-1]:
            return rs[-1]
        i = bisect_right(ts, t)
        w = (t - ts[i - 1]) / (ts[i] - ts[i - 1])
        return rs[i - 1] + w * (rs[i] - rs[i - 1])

    def discount(self, t: float, spread: float = 0.0) -> float:
        return math.exp(-(self.rate(t) + spread) * t)


def price_from_curve(state: PricingState, curve: ZeroCurve, cal: Calendar = Calendar(),
                     spread: float = 0.0) -> tuple[float, float]:
    """(dirty, clean) per 100 face discounting actual payment dates on the curve."""
    bond = state.bond
    sched = [p for p in build_schedule(bond, cal) if p.end > state.settle]
    cfs = state.cfs100()
    dirty = 0.0
    for p, c in zip(sched, cfs):
        t = max(0.0, year_fraction(DayCount.ACT_365F, state.settle, max(p.pay_date, state.settle)))
        dirty += c * curve.discount(t, spread)
    return dirty, dirty - state.accrued100


def z_spread(state: PricingState, clean: float, curve: ZeroCurve, cal: Calendar = Calendar()) -> float:
    """Constant spread over the curve that reproduces the given clean price (bisection)."""
    lo, hi = -0.10, 1.0

    def f(s: float) -> float:
        return price_from_curve(state, curve, cal, s)[1] - clean

    if f(lo) < 0 or f(hi) > 0:
        raise ValueError("clean price outside the solvable z-spread range")
    for _ in range(200):
        mid = (lo + hi) / 2
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-15:
            break
    return (lo + hi) / 2
