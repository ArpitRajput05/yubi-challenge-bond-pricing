"""System-level invariants: determinism, reproducible output, end-to-end run."""
import hashlib
import os
import subprocess
import sys
from pathlib import Path

from bondengine.cli import main

ROOT = Path(__file__).resolve().parents[1]


def _run(tmp: Path) -> bytes:
    assert main(["--input", str(ROOT / "data/sample_bonds.csv"),
                 "--curve", str(ROOT / "data/sample_curve.csv"), "--output-dir", str(tmp)]) == 0
    return (tmp / "results.csv").read_bytes()


def test_byte_identical_output_across_runs(tmp_path):
    a, b = _run(tmp_path / "a"), _run(tmp_path / "b")
    assert a == b
    assert hashlib.sha256(a).hexdigest() == hashlib.sha256(b).hexdigest()


def test_deterministic_across_processes(tmp_path):
    outs = []
    for i in range(2):
        d = tmp_path / str(i)
        env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONHASHSEED": str(i * 777)}
        subprocess.run([sys.executable, "-m", "bondengine", "--input", str(ROOT / "data/sample_bonds.csv"),
                        "--output-dir", str(d)], check=True, capture_output=True, env=env)
        outs.append((d / "results.csv").read_bytes())
    assert outs[0] == outs[1]


def test_sample_results_are_finite_and_consistent(tmp_path):
    import csv, math
    _run(tmp_path)
    with open(tmp_path / "results.csv", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 12
    for r in rows:
        clean, acc, dirty = float(r["clean"]), float(r["accrued"]), float(r["dirty"])
        assert abs(dirty - (clean + acc)) < 2e-6            # dirty = clean + accrued (6dp rounding)
        assert all(math.isfinite(float(r[k])) for k in ("ytm_pct", "modified", "convexity", "dv01"))
        assert float(r["modified"]) >= 0 and float(r["convexity"]) >= 0


def test_bad_input_reports_line_number(tmp_path):
    import pytest
    bad = tmp_path / "bad.csv"
    bad.write_text("id,face,coupon,freq,issue,maturity,daycount,bdc,settle,yield,clean_price\n"
                   "X,100,0.05,3,2020-01-01,2030-01-01,30/360,FOLLOWING,2026-01-01,0.05,\n")
    with pytest.raises(ValueError, match="line 2"):
        main(["--input", str(bad), "--output-dir", str(tmp_path / "o")])
