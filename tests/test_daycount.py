from datetime import date
from fractions import Fraction

import pytest

from bondengine.daycount import DayCount, days_30_360_us, year_fraction, year_fraction_exact


def test_30_360_us_month_end_rules():
    assert days_30_360_us(date(2024, 1, 31), date(2024, 3, 31)) == 60
    assert days_30_360_us(date(2024, 1, 30), date(2024, 3, 31)) == 60
    assert days_30_360_us(date(2024, 1, 29), date(2024, 3, 31)) == 62   # d1<30 -> d2 stays 31


def test_30e_360_differs_from_us():
    assert year_fraction(DayCount.THIRTY_E_360, date(2024, 1, 29), date(2024, 3, 31)) == pytest.approx(61 / 360)


def test_act_360_and_365f():
    assert year_fraction(DayCount.ACT_360, date(2024, 1, 1), date(2024, 7, 1)) == pytest.approx(182 / 360)
    assert year_fraction(DayCount.ACT_365F, date(2024, 1, 1), date(2024, 7, 1)) == pytest.approx(182 / 365)


def test_act_act_isda_textbook_example():
    # ISDA definitions example: 1 Nov 2003 -> 1 May 2004 = 61/365 + 121/366
    yf = year_fraction_exact(DayCount.ACT_ACT_ISDA, date(2003, 11, 1), date(2004, 5, 1))
    assert yf == Fraction(61, 365) + Fraction(121, 366)
    assert float(yf) == pytest.approx(0.497724, abs=1e-6)


def test_act_act_isda_multi_year_and_leap():
    assert year_fraction(DayCount.ACT_ACT_ISDA, date(2020, 1, 1), date(2022, 1, 1)) == pytest.approx(2.0)
    assert year_fraction(DayCount.ACT_ACT_ISDA, date(2024, 1, 1), date(2024, 12, 31)) == pytest.approx(365 / 366)


def test_act_act_icma_regular_period_is_exactly_one_over_freq():
    s, e = date(2024, 2, 15), date(2024, 8, 15)
    assert year_fraction_exact(DayCount.ACT_ACT_ICMA, s, e, ref_start=s, ref_end=e, freq=2) == Fraction(1, 2)


def test_icma_requires_reference_period():
    with pytest.raises(ValueError):
        year_fraction(DayCount.ACT_ACT_ICMA, date(2024, 1, 1), date(2024, 2, 1))


def test_zero_length_and_reversed():
    d = date(2024, 2, 29)
    for dc in (DayCount.THIRTY_360_US, DayCount.ACT_360, DayCount.ACT_ACT_ISDA):
        assert year_fraction(dc, d, d) == 0.0
    with pytest.raises(ValueError):
        year_fraction(DayCount.ACT_360, date(2024, 3, 1), d)


def test_additivity_for_act_conventions():
    a, b, c = date(2023, 5, 3), date(2024, 2, 29), date(2025, 9, 30)
    for dc in (DayCount.ACT_360, DayCount.ACT_365F, DayCount.ACT_ACT_ISDA):
        assert year_fraction_exact(dc, a, b) + year_fraction_exact(dc, b, c) == year_fraction_exact(dc, a, c)


def test_parse_aliases():
    assert DayCount.parse(" act/365 ") is DayCount.ACT_365F
    with pytest.raises(ValueError):
        DayCount.parse("nonsense")
