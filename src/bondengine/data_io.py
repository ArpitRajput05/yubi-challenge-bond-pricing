"""CSV loaders for term sheets and market data."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from .bond import Bond
from .calendars import BDC
from .curve import ZeroCurve
from .daycount import DayCount


@dataclass(frozen=True)
class BondRow:
    bond: Bond
    settle: date
    ytm: float | None
    clean: float | None


def _opt(s: str | None) -> float | None:
    return float(s) if s not in (None, "") else None


def _opt_bool(s: str | None) -> bool | None:
    if s in (None, ""):
        return None
    val = s.strip().lower()
    if val in ("true", "1", "yes"):
        return True
    if val in ("false", "0", "no"):
        return False
    raise ValueError(f"invalid boolean for eom: {s!r}")


def load_bonds(path: str | Path) -> list[BondRow]:
    rows = []
    with open(path, newline="", encoding="utf-8") as fh:
        for n, r in enumerate(csv.DictReader(fh), start=2):
            try:
                bond = Bond(
                    id=r["id"], face=Decimal(r["face"]), coupon=Decimal(r["coupon"]),
                    freq=int(r["freq"]), issue=date.fromisoformat(r["issue"]),
                    maturity=date.fromisoformat(r["maturity"]),
                    daycount=DayCount.parse(r["daycount"]), bdc=BDC.parse(r["bdc"]),
                    eom=_opt_bool(r.get("eom")),
                )
                ytm, clean = _opt(r.get("yield")), _opt(r.get("clean_price"))
                if (ytm is None) == (clean is None):
                    raise ValueError("exactly one of yield / clean_price must be filled")
                rows.append(BondRow(bond, date.fromisoformat(r["settle"]), ytm, clean))
            except (KeyError, ValueError, ArithmeticError) as e:
                raise ValueError(f"{path} line {n}: {e}") from e
    return rows


def load_curve(path: str | Path) -> ZeroCurve:
    with open(path, newline="", encoding="utf-8") as fh:
        pts = sorted((float(r["tenor_years"]), float(r["zero_rate"])) for r in csv.DictReader(fh))
    return ZeroCurve(tuple(p[0] for p in pts), tuple(p[1] for p in pts))
