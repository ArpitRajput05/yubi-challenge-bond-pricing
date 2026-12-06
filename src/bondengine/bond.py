"""Term sheet (immutable, validated)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .calendars import BDC
from .daycount import DayCount
from .dates import is_month_end

VALID_FREQ = (1, 2, 4, 12)


@dataclass(frozen=True)
class Bond:
    id: str
    face: Decimal
    coupon: Decimal                 # annual rate as decimal, 0.075 = 7.5 %
    freq: int                       # coupons per year
    issue: date
    maturity: date
    daycount: DayCount = DayCount.THIRTY_360_US
    bdc: BDC = BDC.MODIFIED_FOLLOWING
    eom: bool | None = None         # None -> follow maturity (month-end maturity => EOM rule)

    def __post_init__(self) -> None:
        if self.face <= 0:
            raise ValueError("face must be > 0")
        if not (Decimal(0) <= self.coupon < Decimal(1)):
            raise ValueError("coupon must be in [0, 1) as an annual decimal rate")
        if self.freq not in VALID_FREQ:
            raise ValueError(f"freq must be one of {VALID_FREQ}")
        if self.issue >= self.maturity:
            raise ValueError("issue must be before maturity")

    @property
    def use_eom(self) -> bool:
        return is_month_end(self.maturity) if self.eom is None else self.eom
