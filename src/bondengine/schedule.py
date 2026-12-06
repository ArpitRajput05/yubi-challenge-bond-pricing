"""Coupon schedule generation (backward from maturity)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from functools import lru_cache

from .bond import Bond
from .calendars import Calendar
from .dates import add_months
from .daycount import DayCount, year_fraction_exact


@dataclass(frozen=True)
class Period:
    start: date            # reference period start (may precede issue for a short first coupon)
    end: date              # unadjusted period end (accrual date)
    accrual_start: date    # max(start, issue)
    coupon: Fraction       # cash coupon in currency units (exact)
    pay_date: date         # business-day adjusted payment date


def ref_kwargs(bond: Bond, p_start: date, p_end: date) -> dict:
    return {"ref_start": p_start, "ref_end": p_end, "freq": bond.freq}


def _fixed_coupon(bond: Bond) -> Fraction:
    return Fraction(bond.face) * Fraction(bond.coupon) / bond.freq


@lru_cache(maxsize=8192)
def build_schedule(bond: Bond, cal: Calendar = Calendar()) -> tuple[Period, ...]:
    step = 12 // bond.freq
    dates = [bond.maturity]
    k = 0
    while dates[-1] > bond.issue:
        k += 1
        dates.append(add_months(bond.maturity, -k * step, bond.use_eom))
    dates.reverse()

    periods = []
    for i in range(1, len(dates)):
        start, end = dates[i - 1], dates[i]
        accr_start = max(start, bond.issue)
        kw = ref_kwargs(bond, start, end)
        if bond.daycount in (DayCount.ACT_360, DayCount.ACT_365F):
            # actual/360-style bonds: cash coupon = rate * accrual fraction
            coupon = Fraction(bond.face) * Fraction(bond.coupon) * year_fraction_exact(
                bond.daycount, accr_start, end, **kw)
        else:
            coupon = _fixed_coupon(bond)
            if accr_start > start:  # short first coupon: pro-rate
                coupon *= year_fraction_exact(bond.daycount, accr_start, end, **kw) / \
                    year_fraction_exact(bond.daycount, start, end, **kw)
        periods.append(Period(start, end, accr_start, coupon, cal.adjust(end, bond.bdc)))
    return tuple(periods)
