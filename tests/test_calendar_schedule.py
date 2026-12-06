from datetime import date
from decimal import Decimal

import pytest

from bondengine import BDC, Calendar
from bondengine.dates import add_months
from bondengine.schedule import build_schedule
from conftest import make_bond


def test_weekend_adjustments():
    cal = Calendar()
    sat = date(2024, 6, 15)
    assert cal.adjust(sat, BDC.FOLLOWING) == date(2024, 6, 17)
    assert cal.adjust(sat, BDC.PRECEDING) == date(2024, 6, 14)
    assert cal.adjust(sat, BDC.UNADJUSTED) == sat


def test_modified_following_does_not_cross_month():
    cal = Calendar()
    d = date(2024, 8, 31)  # Saturday
    assert cal.adjust(d, BDC.FOLLOWING) == date(2024, 9, 2)
    assert cal.adjust(d, BDC.MODIFIED_FOLLOWING) == date(2024, 8, 30)


def test_holidays_respected():
    cal = Calendar("X", frozenset({date(2024, 6, 17)}))
    assert cal.adjust(date(2024, 6, 15), BDC.FOLLOWING) == date(2024, 6, 18)
    assert cal.add_business_days(date(2024, 6, 14), 1) == date(2024, 6, 18)


def test_add_months_eom_and_clamp():
    assert add_months(date(2024, 8, 31), -6, eom=False) == date(2024, 2, 29)
    assert add_months(date(2025, 2, 28), -6, eom=True) == date(2024, 8, 31)
    assert add_months(date(2025, 2, 28), -6, eom=False) == date(2024, 8, 28)
    assert add_months(date(2024, 1, 31), 1) == date(2024, 2, 29)  # leap


def test_regular_schedule_dates_and_count():
    b = make_bond()
    s = build_schedule(b)
    assert len(s) == 20
    assert s[0].start == b.issue and s[-1].end == b.maturity
    assert all(p1.end == p2.start for p1, p2 in zip(s, s[1:]))      # contiguous, no gaps/overlaps
    assert all(p.coupon == Decimal("3") for p in s)


def test_eom_rule_follows_month_end_maturity():
    b = make_bond(issue=date(2023, 2, 28), maturity=date(2028, 2, 29))
    ends = [p.end for p in build_schedule(b)]
    assert date(2027, 8, 31) in ends and date(2027, 2, 28) in ends
    b2 = make_bond(issue=date(2023, 2, 28), maturity=date(2028, 2, 29), eom=False)
    assert date(2027, 8, 29) in [p.end for p in build_schedule(b2)]


def test_short_first_coupon_is_prorated():
    b = make_bond(issue=date(2025, 11, 15), maturity=date(2030, 8, 15))
    s = build_schedule(b)
    assert s[0].start == date(2025, 8, 15) and s[0].accrual_start == b.issue
    assert 0 < s[0].coupon < s[1].coupon


def test_payment_dates_adjusted_accrual_dates_not():
    b = make_bond(issue=date(2024, 1, 1), maturity=date(2026, 6, 15))  # 15 Jun 2024 is Saturday
    p = next(x for x in build_schedule(b) if x.end == date(2024, 6, 15))
    assert p.pay_date == date(2024, 6, 17)


def test_actual_360_coupons_scale_with_period_length():
    from bondengine import DayCount
    b = make_bond(daycount=DayCount.ACT_360, freq=2)
    cs = {p.coupon for p in build_schedule(b)}
    assert len(cs) > 1  # 181/182/183/184-day periods give different cash coupons


@pytest.mark.parametrize("kw", [dict(freq=3), dict(face=Decimal(0)), dict(coupon=Decimal("1.2")),
                                dict(issue=date(2032, 1, 1))])
def test_invalid_term_sheets_rejected(kw):
    with pytest.raises(ValueError):
        make_bond(**kw)
