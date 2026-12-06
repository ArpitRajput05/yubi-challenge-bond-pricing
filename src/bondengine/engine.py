"""High-level API: one call -> full quote."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .bond import Bond
from .calendars import Calendar
from .pricer import build_state, clean_price, solve_yield
from .risk import risk_measures


@dataclass(frozen=True)
class Quote:
    bond_id: str
    settle: date
    ytm: float
    clean: float
    dirty: float
    accrued: float
    next_coupon: date
    macaulay: float
    modified: float
    convexity: float
    dv01: float
    elasticity: float


def price_bond(bond: Bond, settle: date, *, ytm: float | None = None,
               clean: float | None = None, cal: Calendar = Calendar()) -> Quote:
    """Give exactly one of ytm / clean. Returns price, accrued, yield and risk."""
    if (ytm is None) == (clean is None):
        raise ValueError("provide exactly one of ytm or clean")
    state = build_state(bond, settle, cal)
    if ytm is None:
        ytm = solve_yield(state, clean)
    clean_px = clean_price(state, ytm) if clean is None else clean
    r = risk_measures(state, ytm)
    return Quote(bond.id, settle, ytm, clean_px, r.dirty, state.accrued100, state.next_coupon,
                 r.macaulay, r.modified, r.convexity, r.dv01, r.elasticity)
