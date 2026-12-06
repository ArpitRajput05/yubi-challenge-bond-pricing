**Submission Header:** Problem 1 – High-Precision Bond Pricing Engine
**Candidate Name:** Arpit Rajput
**Institution & Roll Identifier:** Vellore Institute of Technology Bhopal | 23BCE10530
**GitHub Repository Link:** https://github.com/ArpitRajput05/yubi-challenge-bond-pricing
**Target Commit Hash:** Frozen `main` HEAD at cutoff (verified via `git rev-parse HEAD`)

## 1. Problem Definition
Given a bond term sheet (face, coupon, frequency, issue/maturity dates, day-count, business-day convention), market data (yield or clean price, zero curve), and settlement date, compute deterministic clean/dirty prices, accrued interest, yield-to-maturity, rate-risk sensitivities, and price elasticity at high throughput.

## 2. Solution Approach with Use-Case
Workflow: (1) supply bonds and optional zero curve in CSVs, (2) run the single command, (3) read `outputs/results.csv` for clean/dirty/accrued prices, YTM, duration, convexity, DV01, elasticity, and curve price. Reverse quoting accepts a clean price and solves YTM.
Trade-off: exact rational `Fraction` day-counts and a 40-digit `Decimal` reference ensure precision, while a float/NumPy kernel provides throughput. Both paths are verified for parity (`rel <= 1e-12`).

## 3. User Interface Design
Headless CLI (`python -m bondengine`), CSV I/O, and Python API (`price_bond(bond, settle, ytm=|clean=)`). A deterministic CLI was chosen over a GUI for headless container execution and strict reproducibility.

## 4. System Architecture & Technical Approach
**Formulation:** `Dirty = Σ CF_i / (1 + y/f)^(w + i)` and `Clean = Dirty − Accrued`, with `w = 1 - dcf(prev, settle)/dcf(prev, next)`. Sensitivities (`Macaulay`, `Modified`, `Convexity`, `DV01`, `Elasticity = -ModDur * y`) use closed-form analytic derivatives; `arc_elasticity_of_demand(p0, q0, p1, q1)` measures quantity response.
**Data structures & algorithms:** Immutable `Bond` validates term sheets. `build_schedule` generates periods backward from maturity via anchor-based `add_months` (no date drift), handling EOM rules and pro-rated short first coupons. `PricingState` freezes exact `Fraction` cash flows and `w`. `solve_yield` uses safeguarded Newton-Raphson with bisection fallback (unique root since price strictly decreases in yield). Batch pricing packs states into padded `(N, M)` NumPy matrices and discounts in one `exp(-times * log(v))` kernel. `curve.py` handles linear zero-curve discounting and bisection Z-spread.

## 5. Invariants, Concurrency & Edge Conditions
**Invariants (59 automated tests):** par bond on coupon date = 100; zero-coupon closed form; `dirty == clean + accrued`; accrued in `[0, coupon]` and monotone in period; price strictly decreasing in yield; price→yield→price round-trip (`abs <= 1e-9` on 300 random bonds × 5 yields); float vs 40-digit `Decimal` parity (`rel <= 1e-12`); batch vs scalar parity (`rel <= 1e-12`); byte-identical CSV across runs and `PYTHONHASHSEED` subprocesses; analytic risk vs finite differences; Macaulay = maturity for zero coupons; contiguous periods.
**Edge cases:** Feb 29 leap dates, EOM clamping, Modified Following month-end rollbacks, short first stubs, 1-day-to-maturity, negative yields, invalid CSV inputs (with line numbers), impossible prices, and all six day-counts (`30/360 US`, `30E/360`, `ACT/360`, `ACT/365F`, `ACT/ACT ISDA`, `ACT/ACT ICMA`). Optional `test_quantlib_crosscheck.py` provides 11 `QuantLib==1.44` parity tests.
**Concurrency:** Frozen dataclasses and pure functions; `lru_cache` keys on immutable inputs with zero shared mutable state.

## 6. Empirical Benchmarks & Performance Metrics
**Environment:** Windows AMD64, Python 3.12.15, NumPy 2.5.4. Synthetic book: 1–60 coupons, `freq ∈ {1, 2, 4}`, random stubs, yields `−0.5%` to `15%` (seeds 7/11).
* Vectorised NumPy kernel: **1.17M bonds/s** (1,000,000 bonds in 0.854 s; 200,000 bonds at 0.88M–1.12M bonds/s).
* NumPy vs trimmed Python loop (20,000 bonds): **4.3×–5.3×** speedup.
* End-to-end latency (cold cache, 2,000 bonds): **p50 = 328–363 µs**, **p99 = 822–1,370 µs**.

## 7. Trade-Off Analysis & Scalability Limits
`Fraction` schedule/state construction (~330–360 µs/bond) dominates over the vectorised kernel (~0.9 µs/bond). At 10× scale, state generation and `(N, M)` matrix memory become bottlenecks (mitigated by 50k-bond chunking).
**10× Remediation:** Cache `(bond, settle)` cash-flow matrices across market ticks, parallelize state construction across processes, or port schedule/kernel loops to Rust/C++.

## 8. AI Assistance Audit Log (Mandatory)
**Tools:** AI coding assistants and `pytest`.
1. **Docker Base-Image Mismatch:** Original `Dockerfile` used `python:3.11.9-slim` with `numpy==2.5.4`. `uv pip compile --python-version 3.11` failed because `numpy==2.5.4` requires `Python >=3.12`. Fixed by updating `Dockerfile` to `python:3.12-slim` and `pyproject.toml` to `>=3.12`.
2. **Per-100 Price Convention:** Early CSV input quoted `1012.5` for a 1000-face bond while the engine quotes per 100, yielding `−63%`. Fixed CSV to `101.25`.
3. **Subprocess Env Stripping:** Cross-process determinism test stripped `os.environ`, risking Windows failures. Fixed by merging `{**os.environ, ...}` with varying `PYTHONHASHSEED`.
