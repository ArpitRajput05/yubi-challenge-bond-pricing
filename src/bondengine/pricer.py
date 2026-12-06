"""Pricing core: accrued interest, price<->yield, exact Decimal reference pricer."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, localcontext
from fractions import Fraction

from .bond import Bond
from .calendars import Calendar
from .daycount import year_fraction_exact
from .schedule import build_schedule, ref_kwargs


@dataclass(frozen=True)
class PricingState:
    """Everything needed to price one bond on one settlement date (exact, immutable)."""

    bond: Bond
    settle: date
    prev_coupon: date
    next_coupon: date
    w: Fraction                     # fraction of the current period left (1 on a coupon date)
    accrued: Fraction               # accrued interest in currency units
    amounts: tuple                  # remaining cash flows (currency units), redemption in the last

    def times(self) -> list[float]:
        w = float(self.w)
        return [w + i for i in range(len(self.amounts))]

    def cfs100(self) -> list[float]:
        scale = Fraction(100) / Fraction(self.bond.face)
        return [float(a * scale) for a in self.amounts]

    @property
    def accrued100(self) -> float:
        return float(self.accrued / Fraction(self.bond.face) * 100)


def build_state(bond: Bond, settle: date, cal: Calendar = Calendar()) -> PricingState:
    if settle < bond.issue:
        raise ValueError(f"settlement {settle} is before issue {bond.issue}")
    if settle >= bond.maturity:
        raise ValueError(f"settlement {settle} is on/after maturity {bond.maturity}")
    sched = build_schedule(bond, cal)
    k = next(i for i, p in enumerate(sched) if p.start <= settle < p.end)
    p = sched[k]
    kw = ref_kwargs(bond, p.start, p.end)
    dc = bond.daycount
    full = year_fraction_exact(dc, p.start, p.end, **kw)
    w = 1 - year_fraction_exact(dc, p.start, settle, **kw) / full
    elapsed = year_fraction_exact(dc, p.accrual_start, settle, **kw) / \
        year_fraction_exact(dc, p.accrual_start, p.end, **kw)
    amounts = [q.coupon for q in sched[k:]]
    amounts[-1] = amounts[-1] + Fraction(bond.face)
    return PricingState(bond, settle, p.start, p.end, w, p.coupon * elapsed, tuple(amounts))


# ---------------------------------------------------------------- float fast path
def _check_y(y: float, f: int) -> float:
    v = 1.0 + y / f
    if v <= 0.0:
        raise ValueError(f"yield {y} is below -freq (discount factor undefined)")
    return v


def dirty_from_yield(times, cfs, y: float, f: int) -> float:
    v = _check_y(y, f)
    return sum(c * v ** (-t) for t, c in zip(times, cfs))


def dirty_and_slope(times, cfs, y: float, f: int) -> tuple[float, float]:
    v = _check_y(y, f)
    p = d = 0.0
    for t, c in zip(times, cfs):
        pv = c * v ** (-t)
        p += pv
        d -= pv * t / (f * v)
    return p, d


def dirty_price(state: PricingState, ytm: float) -> float:
    """Dirty price per 100 face at the given yield (compounded at the coupon frequency)."""
    return dirty_from_yield(state.times(), state.cfs100(), ytm, state.bond.freq)


def clean_price(state: PricingState, ytm: float) -> float:
    return dirty_price(state, ytm) - state.accrued100


def solve_yield(state: PricingState, clean: float, tol: float = 1e-13, max_iter: int = 200) -> float:
    """Yield from clean price. Safeguarded Newton (bisection fallback) on a bracket.

    Price is strictly decreasing in yield, so a bracketed root is unique.
    """
    f = state.bond.freq
    target = clean + state.accrued100
    if target <= 0:
        raise ValueError("dirty price must be positive")
    t, c = state.times(), state.cfs100()
    lo, hi = -0.5 * f, 1.0

    def g(y: float) -> float:
        return dirty_from_yield(t, c, y, f) - target

    if g(lo) < 0:
        raise ValueError("price too high: implied yield below the supported range")
    while g(hi) > 0:
        hi *= 2.0
        if hi > 1e4:
            raise ValueError("price too low: no yield found")
    x = min(max(float(state.bond.coupon) or 0.05, lo + 1e-9), hi - 1e-9)
    for _ in range(max_iter):
        p, d = dirty_and_slope(t, c, x, f)
        fx = p - target
        if abs(fx) < tol * max(1.0, target):
            return x
        if fx > 0:
            lo = x
        else:
            hi = x
        nxt = x - fx / d if d != 0 else (lo + hi) / 2
        if not (lo < nxt < hi):
            nxt = (lo + hi) / 2
        if abs(nxt - x) < 1e-15:
            return nxt
        x = nxt
    raise RuntimeError("yield solver did not converge")


# ---------------------------------------------------------------- exact reference
def dirty_price_decimal(state: PricingState, ytm: Decimal | str, prec: int = 40) -> Decimal:
    """Same formula in 40-digit Decimal arithmetic. Reference for parity tests."""
    with localcontext() as ctx:
        ctx.prec = prec
        y = Decimal(ytm)
        f = state.bond.freq
        v = 1 + y / f
        if v <= 0:
            raise ValueError("yield below -freq")
        w = Decimal(state.w.numerator) / Decimal(state.w.denominator)
        scale = Fraction(100) / Fraction(state.bond.face)
        total = Decimal(0)
        for i, a in enumerate(state.amounts):
            cf = Decimal((a * scale).numerator) / Decimal((a * scale).denominator)
            total += cf / (v ** (w + i))
        return +total
