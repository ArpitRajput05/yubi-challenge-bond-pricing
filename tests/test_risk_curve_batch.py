from datetime import date

import numpy as np
import pytest

from bondengine.batch import pad_states, price_bonds_batch, price_matrix, risk_matrix
from bondengine.curve import ZeroCurve, price_from_curve, z_spread
from bondengine.pricer import build_state, dirty_price
from bondengine.risk import arc_elasticity_of_demand, risk_measures
from conftest import make_bond, random_bonds


def test_closed_form_risk_matches_finite_differences():
    s = build_state(make_bond(), date(2026, 5, 4))
    y, h = 0.07, 1e-5
    p0, up, dn = dirty_price(s, y), dirty_price(s, y + h), dirty_price(s, y - h)
    r = risk_measures(s, y)
    assert r.dirty == pytest.approx(p0, rel=1e-13)
    assert r.modified == pytest.approx(-(up - dn) / (2 * h) / p0, rel=1e-7)
    assert r.convexity == pytest.approx((up - 2 * p0 + dn) / h**2 / p0, rel=1e-4)
    assert r.dv01 == pytest.approx(-(dirty_price(s, y + 1e-4) - dirty_price(s, y - 1e-4)) / 2, rel=1e-4)
    assert r.elasticity == pytest.approx(-r.modified * y)


def test_macaulay_equals_maturity_for_zero_coupon():
    from decimal import Decimal
    b = make_bond(coupon=Decimal(0), issue=date(2020, 1, 15), maturity=date(2030, 1, 15))
    r = risk_measures(build_state(b, date(2020, 1, 15)), 0.05)
    assert r.macaulay == pytest.approx(10.0, rel=1e-12)


def test_taylor_second_order_beats_first_order():
    s = build_state(make_bond(), date(2026, 5, 4))
    y, dy = 0.07, 0.01
    r = risk_measures(s, y)
    exact = dirty_price(s, y + dy)
    first = r.dirty * (1 - r.modified * dy)
    second = r.dirty * (1 - r.modified * dy + 0.5 * r.convexity * dy**2)
    assert abs(second - exact) < abs(first - exact)


def test_arc_elasticity_of_demand():
    assert arc_elasticity_of_demand(10, 100, 12, 80) == pytest.approx(-1.2222222, abs=1e-6)
    with pytest.raises(ValueError):
        arc_elasticity_of_demand(10, 100, 10, 90)


def test_batch_matches_scalar_exactly_on_random_book():
    pairs = random_bonds(200, seed=9)
    for settle in {s for _, s in pairs[:5]}:
        bonds = [b for b, s in pairs if b.issue <= settle < b.maturity]
        if not bonds:
            continue
        ys = np.linspace(-0.005, 0.14, len(bonds))
        got = price_bonds_batch(bonds, settle, ys)
        want = [dirty_price(build_state(b, settle), float(y)) for b, y in zip(bonds, ys)]
        np.testing.assert_allclose(got, want, rtol=1e-12)


def test_batch_risk_matches_scalar():
    pairs = random_bonds(60, seed=2)
    states = [build_state(b, s) for b, s in pairs]
    ys = np.full(len(states), 0.06)
    p, md, cv = risk_matrix(*pad_states(states)[:2], ys, pad_states(states)[2])
    for i, st in enumerate(states):
        r = risk_measures(st, 0.06)
        assert (p[i], md[i], cv[i]) == pytest.approx((r.dirty, r.modified, r.convexity), rel=1e-11)


def test_batch_rejects_yield_below_minus_freq():
    with pytest.raises(ValueError):
        price_matrix(np.ones((1, 2)), np.ones((1, 2)), np.array([-3.0]), np.array([2.0]))


def test_empty_batch_returns_empty_arrays():
    times, cfs, freq = pad_states([])
    assert times.shape == (0, 0) and cfs.shape == (0, 0) and freq.shape == (0,)
    assert price_matrix(times, cfs, np.empty(0), freq).shape == (0,)


def test_flat_curve_matches_continuous_discounting():
    s = build_state(make_bond(), date(2026, 3, 1))
    dirty, clean = price_from_curve(s, ZeroCurve((1.0, 30.0), (0.05, 0.05)))
    assert clean == pytest.approx(dirty - s.accrued100)
    assert dirty > 100  # 6% coupon over a 5% curve


def test_curve_interpolation_and_validation():
    c = ZeroCurve((1.0, 3.0), (0.04, 0.06))
    assert c.rate(2.0) == pytest.approx(0.05) and c.rate(0.1) == 0.04 and c.rate(9) == 0.06
    with pytest.raises(ValueError):
        ZeroCurve((2.0, 1.0), (0.1, 0.1))


def test_z_spread_round_trip():
    s = build_state(make_bond(), date(2026, 3, 1))
    curve = ZeroCurve((0.5, 2, 5, 10), (0.055, 0.06, 0.064, 0.067))
    clean = price_from_curve(s, curve, spread=0.0123)[1]
    assert z_spread(s, clean, curve) == pytest.approx(0.0123, abs=1e-10)
