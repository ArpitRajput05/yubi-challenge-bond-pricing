import random
from datetime import date
from decimal import Decimal

import pytest

from bondengine import BDC, Bond, DayCount


def make_bond(**kw) -> Bond:
    d = dict(id="T", face=Decimal(100), coupon=Decimal("0.06"), freq=2,
             issue=date(2021, 1, 15), maturity=date(2031, 1, 15),
             daycount=DayCount.THIRTY_360_US, bdc=BDC.FOLLOWING)
    d.update(kw)
    return Bond(**d)


@pytest.fixture
def bond():
    return make_bond()


def random_bonds(n: int, seed: int = 1):
    """Seeded random valid (bond, settle) pairs across every convention."""
    rng = random.Random(seed)
    out = []
    for i in range(n):
        issue = date(2015, 1, 1).fromordinal(date(2015, 1, 1).toordinal() + rng.randint(0, 3000))
        maturity = issue.fromordinal(issue.toordinal() + rng.randint(200, 365 * 25))
        settle = issue.fromordinal(issue.toordinal() + rng.randint(0, (maturity - issue).days - 1))
        b = make_bond(id=f"R{i}", coupon=Decimal(str(round(rng.uniform(0, 0.12), 4))),
                      freq=rng.choice([1, 2, 4, 12]), issue=issue, maturity=maturity,
                      daycount=rng.choice(list(DayCount)),
                      bdc=rng.choice(list(BDC)))
        out.append((b, settle))
    return out
