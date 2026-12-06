"""Independent cross-check against QuantLib (skipped when QuantLib is not installed)."""
from datetime import date
from decimal import Decimal

import pytest

ql = pytest.importorskip("QuantLib")

from bondengine import BDC, Bond, DayCount, price_bond  # noqa: E402


@pytest.mark.parametrize("y", [0.03, 0.0725, 0.11])
@pytest.mark.parametrize("settle", [(2026, 1, 15), (2026, 3, 10), (2026, 6, 30)])
def test_matches_quantlib_30_360_semiannual(y, settle):
    s = ql.Date(settle[2], settle[1], settle[0])
    qs = ql.Schedule(ql.Date(15, 1, 2021), ql.Date(15, 1, 2031), ql.Period(ql.Semiannual),
                     ql.NullCalendar(), ql.Unadjusted, ql.Unadjusted, ql.DateGeneration.Backward, False)
    ql.Settings.instance().evaluationDate = s
    qb = ql.FixedRateBond(0, 100.0, qs, [0.06], ql.Thirty360(ql.Thirty360.BondBasis))
    r = ql.InterestRate(y, ql.Thirty360(ql.Thirty360.BondBasis), ql.Compounded, ql.Semiannual)
    bond = Bond("Q", Decimal(100), Decimal("0.06"), 2, date(2021, 1, 15), date(2031, 1, 15),
                DayCount.THIRTY_360_US, BDC.UNADJUSTED)
    q = price_bond(bond, date(*settle), ytm=y)
    assert q.clean == pytest.approx(qb.cleanPrice(r.rate(), r.dayCounter(), r.compounding(), r.frequency(), s), abs=1e-7)
    assert q.accrued == pytest.approx(qb.accruedAmount(s), abs=1e-9)


@pytest.mark.parametrize("y", [0.04, 0.09])
def test_matches_quantlib_actact_icma_quarterly(y):
    s = ql.Date(20, 2, 2026)
    qs = ql.Schedule(ql.Date(31, 3, 2022), ql.Date(31, 3, 2030), ql.Period(ql.Quarterly),
                     ql.NullCalendar(), ql.Unadjusted, ql.Unadjusted, ql.DateGeneration.Backward, True)
    ql.Settings.instance().evaluationDate = s
    dcq = ql.ActualActual(ql.ActualActual.ISMA, qs)
    qb = ql.FixedRateBond(0, 100.0, qs, [0.0775], dcq)
    bond = Bond("Q2", Decimal(100), Decimal("0.0775"), 4, date(2022, 3, 31), date(2030, 3, 31),
                DayCount.ACT_ACT_ICMA, BDC.UNADJUSTED)
    q = price_bond(bond, date(2026, 2, 20), ytm=y)
    want = qb.cleanPrice(y, dcq, ql.Compounded, ql.Quarterly, s)
    assert q.clean == pytest.approx(want, abs=1e-6)
    assert q.accrued == pytest.approx(qb.accruedAmount(s), abs=1e-9)
