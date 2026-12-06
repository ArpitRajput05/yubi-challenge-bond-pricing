"""Day-count conventions.

Every convention returns an EXACT rational (fractions.Fraction) so the
Decimal pricer has no float contamination; year_fraction() gives the float.
"""
from __future__ import annotations

from datetime import date
from enum import Enum
from fractions import Fraction


class DayCount(str, Enum):
    THIRTY_360_US = "30/360"        # Bond Basis / 30/360 US (NASD)
    THIRTY_E_360 = "30E/360"        # Eurobond basis
    ACT_360 = "ACT/360"
    ACT_365F = "ACT/365F"
    ACT_ACT_ISDA = "ACT/ACT"        # ISDA: split by calendar year
    ACT_ACT_ICMA = "ACT/ACT-ICMA"   # actual days / (freq * days in reference period)

    @classmethod
    def parse(cls, text: str) -> "DayCount":
        key = text.strip().upper().replace(" ", "")
        aliases = {
            "30/360": cls.THIRTY_360_US, "30/360US": cls.THIRTY_360_US, "BONDBASIS": cls.THIRTY_360_US,
            "30E/360": cls.THIRTY_E_360, "30/360E": cls.THIRTY_E_360,
            "ACT/360": cls.ACT_360, "ACT/365F": cls.ACT_365F, "ACT/365": cls.ACT_365F,
            "ACT/ACT": cls.ACT_ACT_ISDA, "ACT/ACT-ISDA": cls.ACT_ACT_ISDA,
            "ACT/ACT-ICMA": cls.ACT_ACT_ICMA, "ACT/ACT-ISMA": cls.ACT_ACT_ICMA,
        }
        if key not in aliases:
            raise ValueError(f"Unknown day-count convention: {text!r}")
        return aliases[key]


def is_leap(year: int) -> bool:
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def days_30_360_us(d1: date, d2: date) -> int:
    """US bond basis: d1=31 -> 30 ; d2=31 and d1>=30 -> d2=30."""
    a, b = d1.day, d2.day
    if a == 31:
        a = 30
    if b == 31 and a >= 30:
        b = 30
    return 360 * (d2.year - d1.year) + 30 * (d2.month - d1.month) + (b - a)


def days_30e_360(d1: date, d2: date) -> int:
    a, b = min(d1.day, 30), min(d2.day, 30)
    return 360 * (d2.year - d1.year) + 30 * (d2.month - d1.month) + (b - a)


def year_fraction_exact(
    dc: DayCount,
    d1: date,
    d2: date,
    *,
    ref_start: date | None = None,
    ref_end: date | None = None,
    freq: int | None = None,
) -> Fraction:
    """Exact year fraction between d1 and d2 (d2 >= d1)."""
    if d2 < d1:
        raise ValueError(f"d2 ({d2}) must not precede d1 ({d1})")
    if d1 == d2:
        return Fraction(0)
    actual = (d2 - d1).days
    if dc is DayCount.THIRTY_360_US:
        return Fraction(days_30_360_us(d1, d2), 360)
    if dc is DayCount.THIRTY_E_360:
        return Fraction(days_30e_360(d1, d2), 360)
    if dc is DayCount.ACT_360:
        return Fraction(actual, 360)
    if dc is DayCount.ACT_365F:
        return Fraction(actual, 365)
    if dc is DayCount.ACT_ACT_ISDA:
        if d1.year == d2.year:
            return Fraction(actual, 366 if is_leap(d1.year) else 365)
        first = (date(d1.year + 1, 1, 1) - d1).days
        last = (d2 - date(d2.year, 1, 1)).days
        return (
            Fraction(first, 366 if is_leap(d1.year) else 365)
            + (d2.year - d1.year - 1)
            + Fraction(last, 366 if is_leap(d2.year) else 365)
        )
    if dc is DayCount.ACT_ACT_ICMA:
        if ref_start is None or ref_end is None or not freq:
            raise ValueError("ACT/ACT-ICMA needs ref_start, ref_end and freq")
        return Fraction(actual, (ref_end - ref_start).days) / freq
    raise ValueError(f"Unsupported day-count {dc}")


def year_fraction(dc: DayCount, d1: date, d2: date, **kw) -> float:
    return float(year_fraction_exact(dc, d1, d2, **kw))
