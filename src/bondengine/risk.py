"""Interest-rate risk and elasticity (closed-form, no bumping)."""
from __future__ import annotations

from dataclasses import dataclass

from .pricer import PricingState, _check_y


@dataclass(frozen=True)
class RiskMeasures:
    dirty: float
    macaulay: float       # years
    modified: float       # years
    convexity: float      # years^2
    dv01: float           # price change (per 100 face) for +1 bp
    elasticity: float     # (dP/P)/(dy/y) = -ModDur * y


def risk_measures(state: PricingState, ytm: float) -> RiskMeasures:
    f = state.bond.freq
    v = _check_y(ytm, f)
    t, c = state.times(), state.cfs100()
    p = s1 = s2 = 0.0
    for ti, ci in zip(t, c):
        pv = ci * v ** (-ti)
        p += pv
        s1 += pv * ti
        s2 += pv * ti * (ti + 1.0)
    mac = s1 / (f * p)
    mod = mac / v
    conv = s2 / (f * f * v * v * p)
    return RiskMeasures(p, mac, mod, conv, mod * p * 1e-4, -mod * ytm)


def arc_elasticity_of_demand(p0: float, q0: float, p1: float, q1: float) -> float:
    """Midpoint (arc) price elasticity of DEMAND: %change in quantity / %change in price."""
    if p0 + p1 == 0 or q0 + q1 == 0 or p1 == p0:
        raise ValueError("degenerate inputs for arc elasticity")
    return ((q1 - q0) / ((q0 + q1) / 2)) / ((p1 - p0) / ((p0 + p1) / 2))
