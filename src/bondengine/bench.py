"""Benchmarks: vectorised throughput, naive-loop baseline, per-bond latency."""
from __future__ import annotations

import platform
import time
from datetime import date

import numpy as np

from .bond import Bond
from .calendars import Calendar
from .batch import price_matrix
from .pricer import build_state, dirty_from_yield, dirty_price
from decimal import Decimal


def synth_chunk(rng: np.random.Generator, n: int):
    """Random but valid book: 1-60 remaining coupons, f in {1,2,4}, random stub fraction."""
    freq = rng.choice([1, 2, 4], size=n).astype(float)
    m = rng.integers(1, 61, size=n)
    w = rng.uniform(0.0, 1.0, size=n)
    cpn = rng.uniform(0.0, 0.12, size=n)
    ytm = rng.uniform(-0.005, 0.15, size=n)
    mmax = int(m.max())
    idx = np.arange(mmax)
    times = w[:, None] + idx
    mask = idx < m[:, None]
    cfs = np.where(mask, (cpn * 100 / freq)[:, None], 0.0)
    cfs[np.arange(n), m - 1] += 100.0
    return times, cfs, ytm, freq, m


def bench_vectorised(n_total: int = 200_000, chunk: int = 50_000, seed: int = 7) -> dict:
    rng = np.random.default_rng(seed)
    done, secs = 0, 0.0
    while done < n_total:
        n = min(chunk, n_total - done)
        times, cfs, ytm, freq, _ = synth_chunk(rng, n)
        t0 = time.perf_counter()
        price_matrix(times, cfs, ytm, freq)
        secs += time.perf_counter() - t0
        done += n
    return {"bonds": n_total, "seconds": secs, "bonds_per_sec": n_total / secs,
            "us_per_bond_mean": 1e6 * secs / n_total}


def bench_naive_vs_vector(n: int = 20_000, seed: int = 11) -> dict:
    rng = np.random.default_rng(seed)
    times, cfs, ytm, freq, m = synth_chunk(rng, n)
    tl, cl = times.tolist(), cfs.tolist()
    t0 = time.perf_counter()
    for i in range(n):
        k = int(freq[i])
        row_t, row_c = tl[i][: m[i]], cl[i][: m[i]]  # trimmed: fair baseline
        dirty_from_yield(row_t, row_c, float(ytm[i]), k)
    naive = time.perf_counter() - t0
    t0 = time.perf_counter()
    price_matrix(times, cfs, ytm, freq)
    vec = time.perf_counter() - t0
    return {"bonds": n, "naive_seconds": naive, "vector_seconds": vec, "speedup": naive / vec}


def bench_end_to_end_latency(n: int = 2000) -> dict:
    """Per-bond latency incl. term sheet -> schedule -> state -> price (cold schedule cache)."""
    settle = date(2026, 1, 20)
    bonds = []
    for i in range(n):
        bonds.append(Bond(f"B{i}", Decimal(100), Decimal("0.0725") + Decimal(i % 50) / 10000,
                          2, date(2020, 1, 1 + i % 28), date(2030 + i % 20, 1 + i % 12, 1 + (i * 3) % 28)))
    lat = []
    cal = Calendar()
    for b in bonds:
        t0 = time.perf_counter()
        dirty_price(build_state(b, settle, cal), 0.07)
        lat.append(time.perf_counter() - t0)
    a = np.array(lat) * 1e6
    return {"bonds": n, "p50_us": float(np.percentile(a, 50)), "p99_us": float(np.percentile(a, 99)),
            "max_us": float(a.max())}


def environment() -> dict:
    return {"python": platform.python_version(), "numpy": np.__version__,
            "machine": platform.machine(), "system": platform.system()}


def run_all(n_vector: int = 200_000) -> dict:
    return {"environment": environment(),
            "vectorised": bench_vectorised(n_vector),
            "naive_vs_vector": bench_naive_vs_vector(),
            "end_to_end_latency": bench_end_to_end_latency()}
