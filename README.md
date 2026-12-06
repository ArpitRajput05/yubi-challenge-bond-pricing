# Yubi Challenge – Problem 1: High-Precision Bond Pricing Engine

Deterministic, high-throughput fixed-income pricing engine: term sheet → cash-flow schedule → price / yield / accrued → analytic rate risk and elasticity, with a NumPy vectorised path pricing over 1M bonds/s.

## One-Command Run

**Docker (any OS, recommended for evaluation):**
```bash
docker build -t yubi-bond-engine . && docker run --rm yubi-bond-engine
```

**Linux / macOS (`make`):**
```bash
make run          # creates .venv, installs pinned deps, runs all tests, prices sample book + 200k benchmark
```

**Windows / `uv` (PowerShell):**
```powershell
$env:PYTHONPATH="src"; uv run --no-project --python 3.12 --with-requirements requirements.txt python -m pytest; uv run --no-project --python 3.12 --with-requirements requirements.txt python -m bondengine --input data/sample_bonds.csv --curve data/sample_curve.csv --output-dir outputs --bench 200000
```

Outputs are written deterministically to `outputs/results.csv` and `outputs/benchmark.json`.
Other Make targets: `make test`, `make bench` (1,000,000 bonds), `make clean`.
Optional cross-check: install `requirements-quantlib.txt` to enable 11 QuantLib 1.44 parity tests in `tests/test_quantlib_crosscheck.py` (skipped automatically if QuantLib is unavailable).

## Architecture Flow

```
data/sample_bonds.csv ──► data_io ──► Bond (immutable, validated term sheet)
                                        │
                  calendars (BDC) ──►  schedule  (backward from maturity, EOM rule, short stub)
                  daycount (exact Fractions) ─┐   │
                                              ▼   ▼
                                       pricer.build_state  (settle -> w, accrued, remaining cash flows)
                                        │            │              │
                              dirty/clean price   solve_yield     risk (Macaulay, Modified,
                              (float fast path)   (Newton+bisect)  Convexity, DV01, elasticity)
                                        │
          curve (zero curve, Z-spread)  │      batch (NumPy padded matrices: >1M bonds/s)
                                        ▼
                                  engine.price_bond ──► cli ──► outputs/results.csv
```

## Project Layout

| Path | Purpose |
|---|---|
| `src/bondengine/daycount.py` | 30/360 US, 30E/360, ACT/360, ACT/365F, ACT/ACT ISDA, ACT/ACT ICMA (exact `Fraction`s) |
| `src/bondengine/calendars.py` | Weekends/holidays; Following, Modified Following, Preceding, Unadjusted |
| `src/bondengine/schedule.py` | Backward coupon schedule, EOM rule, pro-rated short first coupon, adjusted pay dates |
| `src/bondengine/pricer.py` | Accrued interest, dirty/clean price, safeguarded yield solver, 40-digit `Decimal` reference |
| `src/bondengine/risk.py` | Closed-form duration, convexity, DV01, price-yield elasticity, arc elasticity of demand |
| `src/bondengine/curve.py` | Zero curve interpolation/extrapolation, curve pricing, Z-spread bisection |
| `src/bondengine/batch.py` | Vectorised NumPy pricing & risk across padded cash-flow matrices |
| `src/bondengine/bench.py`, `cli.py` | Throughput/latency benchmarks and CLI entrypoint |
| `tests/` | 59 core unit, edge-case, and invariant tests (+ 11 optional QuantLib parity tests) |

## Pricing & Risk Formulas (per 100 face, yield compounded at frequency `f`)

```
w        = 1 - dcf(prev_coupon, settle) / dcf(prev_coupon, next_coupon)    (1 on a coupon date)
Dirty    = Σ_i CF_i / (1 + y/f)^(w + i)          i = 0 … n-1 (last CF includes redemption)
Accrued  = Coupon × dcf(accrual_start, settle) / dcf(accrual_start, next_coupon)
Clean    = Dirty − Accrued
Macaulay = Σ (t_i/f)·PV_i / Dirty ,  Modified = Macaulay / (1 + y/f)
Convexity = Σ PV_i · t_i(t_i + 1) / (f²(1 + y/f)² · Dirty) ,  DV01 = Modified · Dirty · 1e-4
Elasticity (price w.r.t. yield) = −Modified · y
```

Prices are always quoted **per 100 of face**, regardless of the `face` value in the term sheet.

## Input CSV Format (`data/sample_bonds.csv`)

`id, face, coupon (0.0718 = 7.18%), freq (1/2/4/12), issue, maturity, daycount, bdc, settle, yield, clean_price` (plus optional `eom`).
Fill **exactly one** of `yield` (decimal) or `clean_price` (per 100). Invalid rows fail with the CSV line number.

## Conventions & Assumptions

* Accrual periods use **unadjusted** dates; only **payment dates** are business-day adjusted.
* Yield discounting uses street convention (regular periodic compounding with fractional first period `w`).
* 30/360 US follows NASD bond basis; ACT/360 and ACT/365F pay `rate × accrual fraction` coupons.
* The CLI uses `demo_india_calendar()` (weekends + Jan 26, Aug 15, Oct 2, Dec 25); inject a custom `Calendar` for production markets.
* Price elasticity of demand is supported via per-bond price–yield elasticity (`−ModDur · y`) and `arc_elasticity_of_demand(p0, q0, p1, q1)` for observed price/quantity schedules.
