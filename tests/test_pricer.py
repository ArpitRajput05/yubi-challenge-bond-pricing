from datetime import date
from decimal import Decimal

import pytest

from bondengine import BDC, Bond, DayCount, price_bond
from bondengine.pricer import (build_state, clean_price, dirty_price, dirty_price_decimal, solve_yield)
from conftest import make_bond


def test_par_bond_on_coupon_date_prices_at_100(bond):
    s = build_state(bond, date(2026, 1, 15))
    assert s.accrued == 0
    assert dirty_price(s, 0.06) == pytest.approx(100.0, abs=1e-10)


def test_zero_coupon_closed_form():
    b = make_bond(coupon=Decimal(0), issue=date(2020, 1, 15), maturity=date(2025, 1, 15))
    s = build_state(b, date(2020, 1, 15))
    assert dirty_price(s, 0.06) == pytest.approx(100 / 1.03 ** 10, rel=1e-13)


def test_dirty_equals_clean_plus_accrued_everywhere(bond):
    s = build_state(bond, date(2026, 4, 3))
    assert dirty_price(s, 0.07) == pytest.approx(clean_price(s, 0.07) + s.accrued100, abs=1e-12)


def test_accrued_known_value_30_360(bond):
    # 15 Jan -> 15 Apr = 90 days of a 180-day period => half of 3.00 = 1.50 per 100
    s = build_state(bond, date(2026, 4, 15))
    assert s.accrued100 == pytest.approx(3.0 * 90 / 180, abs=1e-12)


def test_accrued_never_exceeds_coupon_and_is_monotone_in_period(bond):
    prev = -1.0
    d = date(2026, 1, 15)
    from datetime import timedelta
    for k in range(0, 181):
        s = build_state(bond, d + timedelta(days=k))
        assert 0 <= s.accrued100 <= 3.0 + 1e-12
        assert s.accrued100 >= prev - 1e-12 or k == 0
        prev = s.accrued100
        if s.next_coupon != date(2026, 7, 15):
            break


def test_price_decreases_as_yield_increases(bond):
    s = build_state(bond, date(2026, 3, 9))
    ys = [-0.02 + 0.005 * i for i in range(60)]
    ps = [dirty_price(s, y) for y in ys]
    assert all(a > b for a, b in zip(ps, ps[1:]))


def test_yield_price_round_trip_across_random_book():
    from conftest import random_bonds
    from bondengine.calendars import Calendar
    for b, settle in random_bonds(300, seed=3):
        s = build_state(b, settle)
        for y in (-0.01, 0.0, 0.05, 0.12, 0.30):
            if y <= -b.freq:
                continue
            clean = clean_price(s, y)
            assert solve_yield(s, clean) == pytest.approx(y, abs=1e-9), (b, settle, y)


def test_float_matches_40_digit_decimal_reference():
    from conftest import random_bonds
    for b, settle in random_bonds(150, seed=5):
        s = build_state(b, settle)
        for y in ("0.0375", "0.081", "-0.004"):
            assert dirty_price(s, float(y)) == pytest.approx(float(dirty_price_decimal(s, y)), rel=1e-12)


def test_maturity_convergence():
    b = make_bond()
    s = build_state(b, date(2031, 1, 14))
    # one day before maturity: value = (face + last coupon) discounted by 1.03^(-1/180)
    assert dirty_price(s, 0.06) == pytest.approx(103.0 * 1.03 ** (-1 / 180), rel=1e-12)
    assert s.accrued100 == pytest.approx(3.0 * 179 / 180, abs=1e-9)


def test_settlement_bounds():
    b = make_bond()
    with pytest.raises(ValueError):
        build_state(b, b.maturity)
    with pytest.raises(ValueError):
        build_state(b, date(2020, 12, 31))


def test_negative_and_extreme_yields():
    s = build_state(make_bond(), date(2026, 3, 1))
    assert solve_yield(s, clean_price(s, -0.01)) == pytest.approx(-0.01, abs=1e-10)
    assert solve_yield(s, clean_price(s, 0.9)) == pytest.approx(0.9, abs=1e-9)
    with pytest.raises(ValueError):
        dirty_price(s, -2.5)                      # yield below -freq


def test_impossible_prices_rejected():
    s = build_state(make_bond(), date(2026, 3, 1))
    with pytest.raises(ValueError):
        solve_yield(s, -50.0)
    with pytest.raises(ValueError):
        solve_yield(s, 1e12)


def test_leap_day_settlement_and_period_end():
    b = make_bond(issue=date(2023, 8, 29), maturity=date(2028, 2, 29), bdc=BDC.MODIFIED_FOLLOWING)
    q = price_bond(b, date(2024, 2, 29), ytm=0.05)
    assert q.accrued == pytest.approx(0, abs=1e-9)        # Feb-29 is a coupon date (EOM)
    assert q.next_coupon == date(2024, 8, 31)


def test_price_bond_requires_exactly_one_input(bond):
    with pytest.raises(ValueError):
        price_bond(bond, date(2026, 3, 1))
    with pytest.raises(ValueError):
        price_bond(bond, date(2026, 3, 1), ytm=0.05, clean=100.0)


def test_face_amount_does_not_change_price_per_100():
    a = price_bond(make_bond(face=Decimal(100)), date(2026, 3, 1), ytm=0.07)
    b = price_bond(make_bond(face=Decimal(1_000_000)), date(2026, 3, 1), ytm=0.07)
    assert a.dirty == pytest.approx(b.dirty, rel=1e-13)


@pytest.mark.parametrize("dc", list(DayCount))
def test_every_convention_prices_and_round_trips(dc):
    b = make_bond(daycount=dc, issue=date(2022, 3, 31), maturity=date(2032, 9, 30))
    q = price_bond(b, date(2026, 5, 20), ytm=0.0725)
    assert price_bond(b, date(2026, 5, 20), clean=q.clean).ytm == pytest.approx(0.0725, abs=1e-10)
