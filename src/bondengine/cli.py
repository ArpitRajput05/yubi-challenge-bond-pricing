"""Command line: price a CSV of bonds, write results + (optional) benchmark."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from .calendars import demo_india_calendar
from .curve import price_from_curve
from .data_io import load_bonds, load_curve
from .engine import price_bond
from .pricer import build_state

HEADER = ["id", "settle", "ytm_pct", "clean", "accrued", "dirty", "next_coupon",
          "macaulay", "modified", "convexity", "dv01", "elasticity", "curve_dirty"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="bondengine", description=__doc__)
    ap.add_argument("--input", default="data/sample_bonds.csv")
    ap.add_argument("--curve", default=None, help="optional zero-curve CSV")
    ap.add_argument("--output-dir", default="outputs")
    ap.add_argument("--bench", type=int, default=0, help="vectorised benchmark size (0 = skip)")
    args = ap.parse_args(argv)

    cal = demo_india_calendar()
    curve = load_curve(args.curve) if args.curve else None
    out_rows = []
    for row in load_bonds(args.input):
        q = price_bond(row.bond, row.settle, ytm=row.ytm, clean=row.clean, cal=cal)
        cd = ""
        if curve:
            cd = f"{price_from_curve(build_state(row.bond, row.settle, cal), curve, cal)[0]:.6f}"
        out_rows.append([q.bond_id, q.settle.isoformat(), f"{q.ytm * 100:.6f}", f"{q.clean:.6f}",
                         f"{q.accrued:.6f}", f"{q.dirty:.6f}", q.next_coupon.isoformat(),
                         f"{q.macaulay:.6f}", f"{q.modified:.6f}", f"{q.convexity:.6f}",
                         f"{q.dv01:.6f}", f"{q.elasticity:.6f}", cd])

    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "results.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(HEADER)
        w.writerows(out_rows)

    widths = [max(len(str(r[i])) for r in [HEADER] + out_rows) for i in range(len(HEADER))]
    for r in [HEADER] + out_rows:
        print("  ".join(str(c).rjust(widths[i]) for i, c in enumerate(r)))
    print(f"\nWrote {out / 'results.csv'} ({len(out_rows)} bonds)")

    if args.bench:
        from .bench import run_all
        res = run_all(args.bench)
        (out / "benchmark.json").write_text(json.dumps(res, indent=2))
        v, nv, lat = res["vectorised"], res["naive_vs_vector"], res["end_to_end_latency"]
        print(f"\nBenchmark: {v['bonds']:,} bonds -> {v['bonds_per_sec']:,.0f} bonds/s "
              f"(vectorised kernel)")
        print(f"Naive python loop vs NumPy: {nv['speedup']:.1f}x speed-up on {nv['bonds']:,} bonds")
        print(f"End-to-end latency per bond: p50={lat['p50_us']:.0f}us p99={lat['p99_us']:.0f}us")
        print(f"Wrote {out / 'benchmark.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
