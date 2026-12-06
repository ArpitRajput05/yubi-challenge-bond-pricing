"""NumPy-vectorised pricing of many bonds (the throughput path)."""
from __future__ import annotations

from datetime import date

import numpy as np

from .bond import Bond
from .calendars import Calendar
from .pricer import build_state


def pad_states(states) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Pack PricingStates into padded (times, cfs, freq) arrays. Padding has cf = 0."""
    n = len(states)
    if n == 0:
        return np.empty((0, 0)), np.empty((0, 0)), np.empty(0)
    m = max(len(s.amounts) for s in states)
    times = np.zeros((n, m))
    cfs = np.zeros((n, m))
    freq = np.empty(n)
    for i, s in enumerate(states):
        k = len(s.amounts)
        times[i, :k] = s.times()
        cfs[i, :k] = s.cfs100()
        freq[i] = s.bond.freq
    return times, cfs, freq


def price_matrix(times: np.ndarray, cfs: np.ndarray, ytm: np.ndarray, freq: np.ndarray) -> np.ndarray:
    """Dirty prices per 100 for padded cash-flow matrices. One exp() per cash flow."""
    v = 1.0 + ytm / freq
    if np.any(v <= 0):
        raise ValueError("a yield is below -freq")
    return (cfs * np.exp(-times * np.log(v)[:, None])).sum(axis=1)


def risk_matrix(times, cfs, ytm, freq):
    """Dirty price, modified duration, convexity for padded matrices."""
    v = 1.0 + ytm / freq
    pv = cfs * np.exp(-times * np.log(v)[:, None])
    p = pv.sum(axis=1)
    mac = (pv * times).sum(axis=1) / (freq * p)
    conv = (pv * times * (times + 1.0)).sum(axis=1) / (freq * freq * v * v * p)
    return p, mac / v, conv


def price_bonds_batch(bonds: list[Bond], settle: date, ytms, cal: Calendar = Calendar()) -> np.ndarray:
    states = [build_state(b, settle, cal) for b in bonds]
    times, cfs, freq = pad_states(states)
    return price_matrix(times, cfs, np.asarray(ytms, dtype=float), freq)
